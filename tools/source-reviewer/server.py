# /// script
# requires-python = ">=3.12"
# dependencies = ["pygments>=2.19,<3", "watchfiles>=1.1,<2"]
# ///
"""Review AI changes after merge, one section at a time."""

import argparse
import codecs
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from difflib import SequenceMatcher
from functools import lru_cache
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import islice
from pathlib import Path
from string import Template
from threading import Lock, Thread
from typing import NamedTuple
from urllib.parse import parse_qs, urlencode, urlsplit

from pygments import highlight
from pygments.formatters.html import HtmlFormatter
from pygments.lexers import get_lexer_for_filename
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound
from watchfiles import watch

import decisions
import guides
import worklist

PREVIEW_LIMIT = 1024 * 1024
HERE = Path(__file__).parent
PAGE = Template((HERE / "index.html").read_text())
FORMAT = HtmlFormatter(nowrap=True, style="friendly")
ASSETS = {
    "/icon.svg": (
        "image/svg+xml",
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<rect width="32" height="32" rx="8" fill="#087568"/>'
            '<path d="M5 11 16 5l11 6-11 6zM5 16l11 6 11-6M5 21l11 6 11-6" '
            'stroke="white" stroke-width="2" fill="none"/></svg>'
        ),
    ),
    "/style.css": (
        "text/css",
        FORMAT.get_style_defs(".source") + (HERE / "style.css").read_text(),
    ),
    "/appearance.js": ("text/javascript", (HERE / "appearance.js").read_text()),
    "/comment-history.js": ("text/javascript", (HERE / "comment-history.js").read_text()),
    "/comments.js": ("text/javascript", (HERE / "comments.js").read_text()),
    "/linking.js": ("text/javascript", (HERE / "linking.js").read_text()),
    "/review.js": ("text/javascript", (HERE / "review.js").read_text()),
    "/desk.js": ("text/javascript", (HERE / "desk.js").read_text()),
    "/reading.js": ("text/javascript", (HERE / "reading.js").read_text()),
    "/activity.js": ("text/javascript", (HERE / "activity.js").read_text()),
    "/planner.js": ("text/javascript", (HERE / "planner.js").read_text()),
    "/queues.js": ("text/javascript", (HERE / "queues.js").read_text()),
    "/guides.js": ("text/javascript", (HERE / "guides.js").read_text()),
    "/desk.css": ("text/css", (HERE / "desk.css").read_text()),
}


def git(*args: str) -> bytes:
    return subprocess.check_output(
        ["git", "--literal-pathspecs", *args], stderr=subprocess.PIPE, timeout=20
    )


def tracked_files(target: str = ".") -> list[str]:
    # Stage zero, regular files only. Skip symlinks, submodules and conflicts.
    entries = git("ls-files", "--stage", "-z", "--", target)
    names = []
    for entry in entries.split(b"\0"):
        info, _, raw = entry.partition(b"\t")
        if info.startswith(b"100") and info.endswith(b" 0"):
            try:
                name = raw.decode()
            except UnicodeDecodeError:
                continue
            names.append(name)
    return names


def files() -> list[str]:
    return [name for name in tracked_files() if file_stamp(name) is not None]


def tree(names: list[str], selected: str, prefix: str = "", revision: str = "") -> str:
    folders: dict[str, list[str]] = {}
    leaves = []
    for name in names:
        head, sep, tail = name.partition("/")
        if sep:
            folders.setdefault(head, []).append(tail)
        else:
            leaves.append(head)
    items = []
    for folder in sorted(folders, key=str.casefold):
        base = prefix + folder + "/"
        opened = " open" if selected.startswith(base) else ""
        items.append(
            f'<details{opened}><summary title="{escape(base)}"><svg><use href="#folder"/></svg>'
            f"<span>{escape(folder)}</span><small>…</small></summary>"
            f"<div>{tree(folders[folder], selected, base, revision)}</div></details>"
        )
    for leaf in sorted(leaves, key=str.casefold):
        name = prefix + leaf
        active = ' aria-current="page"' if name == selected else ""
        query = {"file": name}
        if revision:
            query["rev"] = revision
        items.append(
            f'<a href="?{escape(urlencode(query))}" title="{escape(name)}"{active}>'
            f'<svg><use href="#file"/></svg><span>{escape(leaf)}</span><small>…</small></a>'
        )
    return "".join(items)


type Key = tuple[str, str, int]  # Commit, original repository path, original line.


# Tables are created independently on first use. Keep these
# definitions as the single source of truth for both creation and validation.
SCHEMA = {
    **decisions.SCHEMA,
    **guides.SCHEMA,
    "comment_links": """
        CREATE TABLE IF NOT EXISTS comment_links (
            comment_id INTEGER PRIMARY KEY REFERENCES comments(id) ON DELETE CASCADE,
            anchors TEXT NOT NULL
        )
    """,
    "important_comments": """
        CREATE TABLE IF NOT EXISTS important_comments (
            comment_id INTEGER PRIMARY KEY REFERENCES comments(id) ON DELETE CASCADE,
            path TEXT NOT NULL, ranges TEXT NOT NULL, revision TEXT NOT NULL
        )
    """,
    "comments": """
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, revision TEXT NOT NULL,
            body TEXT NOT NULL, anchors TEXT NOT NULL,
            resolved INTEGER NOT NULL DEFAULT 0
        )
    """,
}


def schema_tokens(sql: str) -> list[str]:
    # SQLite drops IF NOT EXISTS and may quote names after a table rename.
    tokens = re.findall(r'\w+|[^\s"`\[\];]', sql.casefold())
    if tokens[2:5] == ["if", "not", "exists"]:
        del tokens[2:5]
    return tokens


def schema_warning(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
            tables = db.execute(
                "SELECT name, sql FROM sqlite_schema "
                "WHERE type IN ('table', 'view') AND name NOT GLOB 'sqlite_*'"
            )
            mismatches = [
                name for name, sql in tables
                if schema_tokens(sql) != schema_tokens(SCHEMA.get(name.casefold(), ""))
            ]
    except sqlite3.Error as error:
        return f"Cannot check the review database schema ({error})."
    if not mismatches:
        return ""
    return (
        f"Review database schema mismatch in {', '.join(sorted(mismatches))}. "
        "Back up source-reviewer.sqlite3 and arrange a one-off migration. "
        "The reviewer does not migrate data automatically."
    )


def read_marks(path: Path) -> set[Key]:
    return decisions.read(path)


def set_read(path: Path, keys: list[Key], value: bool) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA["marks"])
        if value:
            db.executemany("INSERT OR IGNORE INTO marks VALUES (?, ?, ?)", keys)
        else:
            db.executemany("DELETE FROM marks WHERE sha=? AND path=? AND line=?", keys)


def ai_subject(subject: str) -> bool:
    return subject.startswith("[AI]")


class Origin(NamedTuple):
    key: Key
    subject: str

    @property
    def ai(self) -> bool:
        return ai_subject(self.subject) and bool(self.key[0].strip("0"))


class Blame(NamedTuple):
    text: str
    origins: list[Origin]


def blame(name: str, revision: str = "") -> Blame:
    output = git(
        "blame", "--porcelain", "--encoding=UTF-8", "--no-textconv",
        *([revision] if revision else []), "--", name,
    )
    # Porcelain omits repeated metadata. The filename belongs to the original
    # commit and can differ from the current path after a rename.
    subjects: dict[str, str] = {}
    paths: dict[str, str] = {}
    lines = []
    origins = []
    sha, original = "", 0
    for record in output.split(b"\n"):
        if record.startswith(b"\t"):
            lines.append(record[1:].removesuffix(b"\r"))
            origins.append(Origin((sha, paths[sha], original), subjects.get(sha, "")))
        elif record.startswith(b"summary "):
            subjects[sha] = record[8:].decode(errors="replace")
        elif record.startswith(b"filename "):
            raw = record[9:]
            if raw.startswith(b'"'):
                raw = codecs.escape_decode(raw[1:-1])[0]
            paths[sha] = raw.decode(errors="backslashreplace")
        elif header := re.match(rb"^([0-9a-f]+) ([0-9]+) [0-9]+", record):
            sha, original = header[1].decode(), int(header[2])
    return Blame(b"\n".join(lines).decode(errors="replace"), origins)


def preview_issue(path: Path) -> str | None:
    if path.stat().st_size > PREVIEW_LIMIT:
        return "Preview limited to files up to 1 MiB."
    if b"\0" in path.read_bytes():
        return "Binary file. No source preview."
    return None


@lru_cache
def git_dirs(root: Path) -> tuple[Path, Path]:
    # The current worktree owns HEAD and the index. Linked worktrees share refs.
    private = git("rev-parse", "--absolute-git-dir")
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(os.fsdecode(private.rstrip(b"\n"))), Path(
        os.fsdecode(common.rstrip(b"\n"))
    )


def review_path() -> Path:
    return git_dirs(Path.cwd())[1] / "source-reviewer.sqlite3"


def workspace_id() -> str:
    # A launch in a sibling worktree or subtree gets its own plan and cursor.
    return hashlib.blake2b(os.fsencode(Path.cwd()), digest_size=12).hexdigest()


def review_version() -> str:
    try:
        return str(review_path().stat().st_mtime_ns)
    except FileNotFoundError:
        return ""


def stamp(path: Path) -> tuple[int, ...]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def file_stamp(name: str) -> tuple[int, ...] | None:
    path = Path(name)
    try:
        if path.is_file() and path.resolve() == path.absolute():
            return stamp(path)
    except FileNotFoundError:
        pass
    return None


class Snapshot(NamedTuple):
    head: bytes
    branch: str
    tracked: frozenset[str]
    folders: frozenset[str]
    stamps: dict[str, tuple[int, ...]]
    version: str

    @property
    def names(self):
        return self.stamps.keys()


class Revision(NamedTuple):
    head: bytes  # Keep the full graph available when browsing an older tree.
    version: str
    blobs: dict[str, tuple[str, int]]

    @property
    def names(self):
        return self.blobs.keys()


type View = Snapshot | Revision


@lru_cache(maxsize=8)
def revision_view(root: Path, head: bytes, sha: str) -> Revision:
    require_commit(head, sha)
    blobs = {}
    for record in git("ls-tree", "-rlz", sha, "--", ".").split(b"\0"):
        info, _, raw = record.partition(b"\t")
        if not info.startswith(b"100"):
            continue
        try:
            name = raw.decode()
        except UnicodeDecodeError:
            continue
        _, _, oid, size = info.split()
        blobs[name] = oid.decode(), int(size)
    return Revision(head, sha, blobs)


@lru_cache(maxsize=512)
def historical_source(root: Path, sha: str, name: str, oid: str, size: int) -> Blame | str:
    if size > PREVIEW_LIMIT:
        return "Preview limited to files up to 1 MiB."
    if b"\0" in git("cat-file", "blob", oid):
        return "Binary file. No source preview."
    return blame(name, sha)


# One entry per file. Never bake read marks into the Git data.
cache: dict[Path, tuple[bytes, tuple[int, ...], Blame | str]] = {}
cache_lock = Lock()
scan_lock = Lock()


def snapshot(
    previous: Snapshot | None = None,
    changed: set[str] | None = None,
    git_changed: bool = True,
) -> Snapshot:
    """Build the initial tree once, then stat only affected paths."""
    dirty = set(changed or ())
    if previous is None or git_changed:
        head = git("rev-parse", "HEAD")
        branch = git("branch", "--show-current").decode(errors="replace").strip()
        tracked = frozenset(tracked_files())
    else:
        head, branch, tracked = previous.head, previous.branch, previous.tracked
    if previous is None or previous.tracked != tracked:
        folders = frozenset(str(p) for name in tracked for p in Path(name).parents)
        dirty.update(tracked if previous is None else previous.tracked ^ tracked)
    else:
        folders = previous.folders
    stamps = previous.stamps.copy() if previous else {}
    for name in dirty:
        signature = file_stamp(name) if name in tracked else None
        if signature is None:
            stamps.pop(name, None)
        else:
            stamps[name] = signature
    root = Path.cwd()
    with cache_lock:
        if previous is None or previous.head != head:
            for path, (commit, signature, _) in list(cache.items()):
                if commit != head or signature != stamps.get(
                    os.path.relpath(path, root)
                ):
                    del cache[path]
        else:
            for name in dirty:
                if stamps.get(name) != previous.stamps.get(name):
                    cache.pop(root / name, None)
    version = str(hash((head, branch, tuple(stamps.items()))))
    return Snapshot(head, branch, tracked, folders, stamps, version)


def updates() -> Generator[Snapshot, None, None]:
    root = Path.cwd()
    private, common = git_dirs(root)
    paths = {root, private, common}
    roots = [p for p in paths if not paths.intersection(p.parents)]
    metadata = {private / "index", private / "HEAD", common / "packed-refs"}
    # The default filter skips .git. Filter events ourselves so ref updates
    # reach linked worktrees, while object writes and editor noise are ignored.
    with closing(
        watch(
            *roots,
            watch_filter=None,
            force_polling=False,
            debounce=200,
            rust_timeout=250,
            yield_on_timeout=True,
        )
    ) as events:
        next(events)  # Install watches before taking the initial snapshot.
        state = snapshot()
        yield state
        for batch in events:
            if not batch:
                continue
            dirty = set()
            git_changed = False
            for _, raw in batch:
                path = Path(raw)
                if (
                    path in metadata
                    or path.is_relative_to(common / "refs/heads")
                    or path.is_relative_to(common / "reftable")
                ):
                    git_changed = True
                elif path.is_relative_to(root):
                    name = str(path.relative_to(root))
                    if name in state.tracked:
                        dirty.add(name)
                    elif name in state.folders:
                        dirty.update(
                            f for f in state.tracked if f.startswith(name + "/")
                        )
            if dirty or git_changed:
                state = snapshot(state, dirty, git_changed)
                yield state


def parsed(
    name: str, head: bytes, expected: tuple[int, ...] | None = None
) -> Blame | str:
    path = Path(name).absolute()
    with cache_lock:
        entry = cache.get(path)
        if expected is not None and entry and entry[:2] == (head, expected):
            return entry[2]
        if path.resolve() != path or not path.is_file():
            raise FileNotFoundError
        signature = stamp(path)
        if entry and entry[:2] == (head, signature):
            return entry[2]
        result = preview_issue(path) or blame(name)
        if stamp(path) != signature:
            raise OSError("File changed during blame")
        cache[path] = head, signature, result
        return result


def view_source(state: View, name: str, *, counting: bool = False) -> Blame | str:
    if isinstance(state, Revision):
        return historical_source(Path.cwd(), state.version, name, *state.blobs[name])
    return parsed(name, state.head, state.stamps[name] if counting else None)


def comment_keys(
    data: Blame, name: str, base: str, later: frozenset[str] = frozenset()
) -> Generator[Key]:
    # A local blame SHA is all zeros. Never treat another edit at the same
    # line number as the same line. Distinguish repeated local text by order.
    seen: dict[str, int] = {}
    path = str(Path(name).absolute())
    for origin, text in zip(data.origins, data.text.split("\n")):
        if origin.key[0].strip("0") and origin.key[0] not in later:
            yield origin.key
            continue
        digest = hashlib.blake2b(text.encode(), digest_size=16).hexdigest()
        seen[digest] = seen.get(digest, 0) + 1
        yield f"local:{base}:{digest}", path, seen[digest]


def valid_comment(text: object) -> bool:
    return isinstance(text, str) and bool(text.strip()) and len(text) <= 8000


def selected_comment_keys(state: View, body: dict, *, include_aliases: bool = False) -> list[Key]:
    name, first, last = (body[k] for k in ("file", "first", "last"))
    if not (isinstance(name, str) and type(first) is int and type(last) is int):
        raise ValueError
    if name not in state.names or body.get("version") != state.version:
        return []
    if isinstance(state, Snapshot) and (
        file_stamp(name) != state.stamps[name] or git("rev-parse", "HEAD") != state.head
        or name not in tracked_files(name)
    ):
        return []
    data = view_source(state, name)
    if isinstance(data, str) or not 1 <= first <= last <= len(data.origins):
        return []
    if isinstance(state, Snapshot) and file_stamp(name) != state.stamps[name]:
        return []
    tip = state.head.decode().strip()
    keys = list(islice(comment_keys(data, name, tip), first - 1, last))
    if include_aliases:
        # A working edit may have been committed since the comment was made.
        # Remove the same identities that can light up the line in the reader.
        for aliases in local_aliases(comment_index(review_path()), data, name, tip):
            keys.extend(islice(aliases, first - 1, last))
    return keys


def add_comment(state: View, body: dict) -> bool:
    text = body["text"]
    if not valid_comment(text):
        raise ValueError
    keys = selected_comment_keys(state, body)
    if not keys:
        return False
    revision = state.version if isinstance(state, Revision) else ""
    with closing(sqlite3.connect(review_path())) as db, db:
        db.execute(SCHEMA["comments"])
        db.execute(
            "INSERT INTO comments(revision, body, anchors) VALUES (?, ?, ?)",
            (revision, text.strip(), json.dumps(keys)),
        )
    return True


class Comment(NamedTuple):
    id: int
    revision: str
    text: str
    resolved: bool
    important: bool
    relinked: bool
    unlinked: bool
    link_version: str


def link_version(anchors: str) -> str:
    return hashlib.blake2b(anchors.encode(), digest_size=12).hexdigest()


def edit_comment(number: int, original: str, text: str) -> bool:
    if type(number) is not int or not 0 < number < 2**63:
        raise ValueError
    if not valid_comment(original) or not valid_comment(text):
        raise ValueError
    # Another tab may have edited this comment while the dialog was open.
    with closing(sqlite3.connect(review_path())) as db, db:
        return db.execute(
            "UPDATE comments SET body = ? WHERE id = ? AND body = ?",
            (text.strip(), number, original),
        ).rowcount == 1


def delete_comment(number: int, original: str) -> bool:
    if type(number) is not int or not 0 < number < 2**63 or not valid_comment(original):
        raise ValueError
    with closing(sqlite3.connect(review_path())) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        return db.execute(
            "DELETE FROM comments WHERE id = ? AND body = ?", (number, original)
        ).rowcount == 1


def resolve_comment(number: int, resolved: bool, original: str | None = None) -> bool:
    if type(number) is not int or not 0 < number < 2**63 or type(resolved) is not bool:
        raise ValueError
    if original is not None and not valid_comment(original):
        raise ValueError
    with closing(sqlite3.connect(review_path())) as db, db:
        return db.execute(
            "UPDATE comments SET resolved = ? WHERE id = ? AND (? IS NULL OR body = ?)",
            (resolved, number, original, original),
        ).rowcount == 1


class CommentIndex(NamedTuple):
    anchors: dict[Key, list[Comment]]
    local_bases: dict[str, set[str]]
    saved: dict[int, dict]


def comment_index(path: Path, *, original: bool = False) -> CommentIndex:
    index = CommentIndex({}, {}, {})
    if not path.exists():
        return index
    with closing(sqlite3.connect(path)) as db:
        db.execute("BEGIN")
        tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "comments" not in tables:
            return index
        # The creation anchors are immutable. Only the active set changes when
        # linking a comment, so its original comparison remains available.
        links = {}
        if "comment_links" in tables and not original:
            links = dict(db.execute("SELECT comment_id, anchors FROM comment_links"))
        stars = {}
        if "important_comments" in tables:
            stars = {
                number: (name, ranges, revision)
                for number, name, ranges, revision in db.execute(
                    "SELECT comment_id, path, ranges, revision FROM important_comments"
                )
            }
        prefix = repository_prefix() if stars else ""
        for number, rev, text, created, resolved in db.execute(
            "SELECT id, revision, body, anchors, resolved FROM comments ORDER BY id"
        ):
            anchors = links.get(number, created)
            keys = json.loads(anchors)
            comment = Comment(
                number, rev, text, bool(resolved), number in stars,
                number in links, not keys, link_version(anchors),
            )
            if comment.important:
                name, ranges, revision = stars[number]
                if name.startswith(prefix):
                    index.saved[number] = {
                        **comment._asdict(), "file": name.removeprefix(prefix),
                        "ranges": [], "savedRanges": json.loads(ranges), "savedRevision": revision,
                    }
            # With no active links, use the immutable creation anchors only
            # for scope and comparison. They must never mark live lines.
            for sha, path_name, line in keys or json.loads(created):
                key = (sha, path_name, line)
                index.anchors.setdefault(key, []).append(comment)
                # A later link in a sibling directory can move the saved
                # fallback outside this launch root. Keep the in-scope star
                # available without revealing the other path or inventing lines.
                if (comment.important and number not in index.saved
                        and (name := scoped_path(key, prefix, Path.cwd()))):
                    index.saved[number] = {
                        **comment._asdict(), "file": name, "ranges": [],
                        "savedRanges": [], "savedRevision": "",
                    }
                if sha.startswith("local:"):
                    index.local_bases.setdefault(path_name, set()).add(sha.split(":")[1])
    return index


@lru_cache(maxsize=128)
def later_commits(root: Path, name: str, base: str, tip: str) -> tuple[str, ...]:
    # A local edit may since have been committed. Only consider lines
    # introduced after its original HEAD, never identical older text.
    if base == tip:
        return ()
    try:
        output = git("rev-list", "--reverse", "--ancestry-path", f"{base}..{tip}", "--", name)
    except subprocess.CalledProcessError:
        return ()  # Original HEAD may have been pruned.
    return tuple(output.decode().splitlines())


def local_aliases(index: CommentIndex, data: Blame, name: str, tip: str) -> list[Generator[Key]]:
    return [
        comment_keys(data, name, base, frozenset(later_commits(Path.cwd(), name, base, tip)))
        for base in index.local_bases.get(str(Path(name).absolute()), ())
    ]


def file_comments(index: CommentIndex, data: Blame, name: str, tip: str) -> list[dict]:
    # Keep separate runs when edits split a commented range.
    matches: dict[Comment, list[list[int]]] = {}
    aliases = local_aliases(index, data, name, tip)
    for n, origin in enumerate(data.origins, 1):
        attached = index.anchors.get(origin.key, ())
        for keys in aliases:
            key = next(keys)
            if key != origin.key:
                attached = [*attached, *index.anchors.get(key, ())]
        for comment in attached:
            if comment.unlinked:
                continue
            runs = matches.setdefault(comment, [])
            if runs and runs[-1][1] == n:
                continue
            if runs and runs[-1][1] == n - 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
    return [
        {**comment._asdict(), "file": name, "ranges": ranges}
        for comment, ranges in matches.items()
    ]


def repository_prefix() -> str:
    return git("rev-parse", "--show-prefix").decode(errors="replace").removesuffix("\n")


def set_important(state: View, body: dict) -> bool:
    number, important = body["id"], body["important"]
    if type(number) is not int or not 0 < number < 2**63 or type(important) is not bool:
        raise ValueError
    path = review_path()
    if not important:
        with closing(sqlite3.connect(path)) as db, db:
            return db.execute(
                "DELETE FROM important_comments WHERE comment_id = ?", (number,)
            ).rowcount == 1

    # Save a fallback location only. Live blame matches always take precedence.
    if body.get("version") != state.version:
        return False
    if body.get("missing") is True:
        if not isinstance(state, Snapshot):
            return False
        missing = []
        tree_counts(state, missing=missing)
        if not any(item["id"] == number for item in missing):
            return False
        # Never take a deleted path or a historical line number from the client.
        # Lost uncommitted text may leave only a path, with no recoverable lines.
        sources = comment_sources(state, number)
        (revision, name), numbers = max(sources.items(), key=lambda item: len(item[1]))
        ranges = line_ranges(numbers)
    else:
        name = body["file"]
        if not isinstance(name, str) or name not in state.names:
            return False
        if isinstance(state, Snapshot) and file_stamp(name) != state.stamps[name]:
            return False
        data = view_source(state, name)
        if isinstance(data, str):
            return False
        revision = state.version if isinstance(state, Revision) else ""
        tip = revision or state.head.decode().strip()
        matches = file_comments(comment_index(path), data, name, tip)
        match = next((item for item in matches if item["id"] == number), None)
        if not match:
            return False
        ranges = match["ranges"]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute(SCHEMA["important_comments"])
        db.execute(
            "INSERT OR IGNORE INTO important_comments VALUES (?, ?, ?, ?)",
            (number, repository_prefix() + name, json.dumps(ranges), revision),
        )
    return True


def scoped_path(key: Key, prefix: str, root: Path) -> str:
    sha, path, _ = key
    if sha.startswith("local:"):
        if not Path(path).is_relative_to(root):
            return ""
        name = str(Path(path).relative_to(root))
    elif path.startswith(prefix):
        name = path.removeprefix(prefix)
    else:
        return ""
    return "" if Path(name).is_absolute() or ".." in Path(name).parts else name


def scoped_anchors(index: CommentIndex) -> Generator[tuple[Comment, str, Key]]:
    """Only expose origins inside this review root, even for deleted files."""
    prefix = repository_prefix()
    root = Path.cwd()
    for key, attached in index.anchors.items():
        name = scoped_path(key, prefix, root)
        if not name:
            continue
        for comment in attached:
            yield comment, name, key


def link_comment(state: View, body: dict) -> bool:
    """Change a pending comment's active links without changing its importance."""
    number, mode = body["id"], body["mode"]
    if (
        type(number) is not int or not 0 < number < 2**63
        or mode not in ("add", "replace", "unlink")
        or not valid_comment(body["original"]) or not isinstance(body["link_version"], str)
    ):
        raise ValueError
    if not isinstance(state, Snapshot):
        return False
    keys = selected_comment_keys(state, body, include_aliases=mode == "unlink")
    if not keys:
        return False
    path, prefix, root = review_path(), repository_prefix(), Path.cwd()
    if not path.exists():
        return False
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        if not decisions.exists(db, "comments"):
            return False
        row = db.execute(
            "SELECT anchors FROM comments WHERE id=? AND body=? AND resolved=0",
            (number, body["original"]),
        ).fetchone()
        if not row:
            return False
        star = None
        if decisions.exists(db, "important_comments"):
            star = db.execute(
                "SELECT path FROM important_comments WHERE comment_id=?", (number,)
            ).fetchone()
        override = None
        if decisions.exists(db, "comment_links"):
            override = db.execute(
                "SELECT anchors FROM comment_links WHERE comment_id=?", (number,)
            ).fetchone()
        anchors = override[0] if override else row[0]
        if link_version(anchors) != body["link_version"]:
            return False
        existing = [tuple(key) for key in json.loads(anchors)]
        scoped = [scoped_path(key, prefix, root) for key in existing or json.loads(row[0])]
        if not any(scoped) and not (star and star[0].startswith(prefix)):
            return False
        if mode == "replace" and existing and not all(scoped):
            raise decisions.Conflict("Some links are outside this directory. Replace them from the repository root.")
        if file_stamp(body["file"]) != state.stamps[body["file"]]:
            return False
        if mode == "add":
            keys = list(dict.fromkeys([*existing, *keys]))
        elif mode == "unlink":
            selected = set(keys)
            keys = [key for key in existing if key not in selected]
            if len(keys) == len(existing):
                return False
        db.execute(SCHEMA["comment_links"])
        db.execute(
            "INSERT INTO comment_links VALUES (?, ?) ON CONFLICT(comment_id) "
            "DO UPDATE SET anchors=excluded.anchors", (number, json.dumps(keys)),
        )
        if star and mode != "unlink":
            db.execute(
                "UPDATE important_comments SET path=?, ranges=?, revision='' WHERE comment_id=?",
                (prefix + body["file"], json.dumps([[body["first"], body["last"]]]), number),
            )
        elif star and (not keys or star[0] == prefix + body["file"]):
            # Don't keep a deliberately removed range as the saved location.
            for key in keys or json.loads(row[0]):
                name = scoped_path(key, prefix, root)
                if name:
                    sha, _, line = key
                    local = sha.startswith("local:") or not keys
                    db.execute(
                        "UPDATE important_comments SET path=?, ranges=?, revision=? WHERE comment_id=?",
                        (prefix + name, json.dumps([] if local else [[line, line]]),
                         "" if local else sha, number),
                    )
                    break
    return True


@lru_cache(maxsize=64)
def path_history(root: Path, base: str, tip: str, name: str) -> tuple[str, str]:
    """Follow individual moves even if later edits replaced the entire file."""
    if base == tip:
        return name, ""
    output = git(
        "log", "--reverse", "--ancestry-path", "--no-show-signature", "--format=%H",
        "--relative", "--name-status", "--diff-filter=RD", "-M", "-z",
        f"{base}..{tip}", "--", ".",
    )
    fields = iter(output.decode(errors="surrogateescape").split("\0")[:-1])
    commit = ""
    for field in fields:
        status = field.lstrip("\n")
        if not status.startswith(("R", "D")):
            commit = status
            continue
        old = next(fields)
        new = next(fields) if status.startswith("R") else ""
        if old == name:
            if not new:
                return name, commit
            name = new
    return name, ""


def renamed_path(base: str, state: View, name: str) -> str | None:
    """Find a rename within the launch directory, including staged moves."""
    if name in state.names:
        return name
    tip = state.version if isinstance(state, Revision) else state.head.decode().strip()
    name, deleted = path_history(Path.cwd(), base, tip, name)
    if deleted:
        return None
    if name in state.names:
        return name
    if isinstance(state, Revision):
        return None
    output = git(
        "diff", "--relative", "--name-status", "--diff-filter=R", "-M", "-z",
        tip, "--", ".",
    )
    fields = iter(output.decode(errors="surrogateescape").split("\0")[:-1])
    for _, old, new in zip(fields, fields, fields, strict=True):
        if old == name and new in state.names:
            return new
    return None


def line_ranges(numbers: list[int]) -> list[list[int]]:
    runs = []
    for number in sorted(set(numbers)):
        if runs and runs[-1][1] == number - 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    return runs


def missing_comments(index: CommentIndex, live: set[int]) -> Generator[dict]:
    # The counts scan must stay cheap. Only show original line numbers here
    # when the anchors already refer to the exact revision that was reviewed.
    pending: dict[Comment, list[tuple[str, Key]]] = {}
    for comment, name, key in scoped_anchors(index):
        if comment.id not in live:
            pending.setdefault(comment, []).append((name, key))
    for comment, anchors in pending.items():
        files = sorted({name for name, _ in anchors})
        item = {**comment._asdict(), "files": files}
        if len(files) == 1 and all(key[0] == comment.revision for _, key in anchors):
            item["originalRanges"] = line_ranges([key[2] for _, key in anchors])
        yield item


def excerpt(name: str, revision: str, lines: list[str], numbers: list[int], radius: int) -> dict:
    """Return exact line numbers and merge any overlapping context blocks."""
    ranges = line_ranges(numbers)
    blocks = []
    for first, last in ranges:
        start, end = max(1, first - radius), min(len(lines), last + radius)
        if blocks and start <= blocks[-1][1] + 1:
            blocks[-1][1] = end
        else:
            blocks.append([start, end])
    return {
        "file": name, "revision": revision, "ranges": ranges,
        "blocks": [[start, lines[start - 1:end]] for start, end in blocks],
        "truncated": sum(end - start + 1 for start, end in blocks) < len(lines),
    }


def compare_lines(
    name: str, base: str, before: Blame, numbers: list[int], target: View, radius: int
) -> dict:
    """Map the original selection to the corresponding changed blocks."""
    revision = target.version if isinstance(target, Revision) else ""
    new_name = renamed_path(base, target, name)
    if not new_name:
        return {"revision": revision, "message": "File is no longer tracked here."}
    after = view_source(target, new_name)
    if isinstance(after, str):
        return {"file": new_name, "revision": revision, "message": after}
    old_lines = before.text.split("\n")
    new_lines = after.text.split("\n") if after.origins else []
    changed, nearby = [], []
    selected = {n - 1 for n in numbers}
    for tag, i, j, start, end in SequenceMatcher(None, old_lines, new_lines).get_opcodes():
        overlap = [k for k in range(i, j) if k in selected]
        if not overlap:
            continue
        if tag == "equal":
            nearby.extend(start + k - i + 1 for k in overlap)
        elif tag == "delete":
            if new_lines:
                nearby.append(min(start + 1, len(new_lines)))
        else:
            changed.extend(range(start + 1, end + 1))
    result = excerpt(new_name, revision, new_lines, changed + nearby, radius)
    result["ranges"] = line_ranges(changed)
    result["line"] = min(changed or nearby, default=1)
    if not changed:
        result["message"] = "No replacement block. Showing nearby lines." if new_lines else "File is empty."
    return result


def changing_commits(head: bytes, base: str, name: str, ranges: list[list[int]]) -> list[str]:
    """Reverse blame calls the commit after each line's last appearance 'previous'."""
    tip = head.decode().strip()
    if base == tip:
        return []
    limits = [f"-L{first},{last}" for first, last in ranges]
    try:
        output = git(
            "blame", "--reverse", "--porcelain", "--no-textconv", *limits,
            f"{base}..{tip}", "--", name,
        )
    except subprocess.SubprocessError:
        return []
    return list(dict.fromkeys(
        line.split(b" ", 2)[1].decode()
        for line in output.split(b"\n") if line.startswith(b"previous ")
    ))


type SourceGroups = dict[tuple[str, str], list[int]]


def local_sources(state: Snapshot, name: str, keys: set[Key]) -> SourceGroups:
    """A local line may have been committed and then changed again."""
    root = Path.cwd()
    base = next(iter(keys))[0].split(":")[1]
    groups: SourceGroups = {}
    try:
        require_commit(state.head, base)
        later = later_commits(root, name, base, state.head.decode().strip())
        commits = frozenset(later)
        for sha in later:
            view = revision_view(root, state.head, sha)
            if name not in view.names:
                continue
            data = view_source(view, name)
            if not isinstance(data, Blame):
                continue
            for n, key in enumerate(comment_keys(data, name, base, commits), 1):
                if key in keys:
                    groups.setdefault((sha, name), []).append(n)
                    keys.remove(key)
            if not keys:
                break
    except (OSError, subprocess.SubprocessError):
        pass
    if keys:
        groups["", name] = []
    return groups


def comment_sources(state: Snapshot, number: int, *, original: bool = False) -> SourceGroups:
    """Reconstruct from the reviewed snapshot or the individual blame origins."""
    index = comment_index(review_path(), original=original)
    groups: SourceGroups = {}
    local: dict[tuple[str, str], set[Key]] = {}
    revision = ""
    for comment, name, key in scoped_anchors(index):
        if comment.id != number:
            continue
        revision = "" if comment.relinked and not comment.unlinked else comment.revision
        sha, _, line = key
        if sha.startswith("local:"):
            local.setdefault((name, sha.split(":")[1]), set()).add(key)
        else:
            groups.setdefault((sha, name), []).append(line)
    if not groups and not local:
        raise FileNotFoundError
    for (name, _), keys in local.items():
        for source, numbers in local_sources(state, name, keys).items():
            groups.setdefault(source, []).extend(numbers)

    # A selection may span several blame commits or predate a rename. Recover
    # its positions in the actual reviewed version when those keys still match.
    root = Path.cwd()
    if revision and any(sha != revision for sha, _ in groups):
        try:
            reviewed = revision_view(root, state.head, revision)
            recovered: SourceGroups = {}
            for sha, name in groups:
                require_commit(state.head, sha)
                reviewed_name = renamed_path(sha, reviewed, name)
                if not reviewed_name or (revision, reviewed_name) in recovered:
                    continue
                data = view_source(reviewed, reviewed_name)
                if isinstance(data, Blame):
                    for n, origin in enumerate(data.origins, 1):
                        if any(c.id == number for c in index.anchors.get(origin.key, ())):
                            recovered.setdefault((revision, reviewed_name), []).append(n)
            if sum(map(len, recovered.values())) == sum(map(len, groups.values())):
                return recovered
        except (FileNotFoundError, subprocess.SubprocessError):
            pass  # Original blame commits can still be available.
    return groups


def comment_context(
    state: Snapshot, number: int, compare: str = "", *, expanded: bool = False,
    original: bool = False,
) -> list[dict]:
    root = Path.cwd()
    radius = 20 if expanded else 2
    groups = comment_sources(state, number, original=original)
    target = revision_view(root, state.head, compare) if compare else state
    sections = []
    for (base, name), numbers in groups.items():
        section = {"file": name, "revision": base}
        sections.append(section)
        if not base:
            section["message"] = "These lines were uncommitted. No matching text was found in Git history."
            if name in target.names:
                section["after"] = {"file": name, "revision": compare}
            continue
        try:
            before_view = revision_view(root, state.head, base)
            if name not in before_view.names:
                raise FileNotFoundError
            before = view_source(before_view, name)
            if isinstance(before, str):
                section["message"] = before
                continue
            if not numbers or min(numbers) < 1 or max(numbers) > len(before.origins):
                raise FileNotFoundError
            section["before"] = excerpt(name, base, before.text.split("\n"), numbers, radius)
            section["changes"] = changing_commits(state.head, base, name, section["before"]["ranges"])
            if name not in state.names:
                # Reverse blame has no "previous" record when the file itself is deleted.
                _, deleted = path_history(root, base, state.head.decode().strip(), name)
                if deleted and deleted not in section["changes"]:
                    section["changes"].append(deleted)
            section["after"] = compare_lines(name, base, before, numbers, target, radius)
        except (OSError, subprocess.SubprocessError):
            section["message"] = "Could not load this file from Git history."
    return sections


type CommitCounts = dict[str, dict[str, tuple[int, int]]]


def tree_counts(
    state: View | None = None, *, by_commit: CommitCounts | None = None,
    comments: list[dict] | None = None, missing: list[dict] | None = None,
) -> dict[str, tuple[int, int]]:
    with scan_lock:
        state = state or snapshot()
        read = read_marks(review_path())
        if missing is not None and comments is None:
            comments = []
        index = comment_index(review_path()) if comments is not None else None
        tip = state.version if isinstance(state, Revision) else state.head.decode().strip()
        counts = {}
        for name in state.names:
            try:
                result = view_source(state, name, counting=True)
            except (OSError, subprocess.SubprocessError):
                continue
            if isinstance(result, str):
                continue
            if index and index.anchors and comments is not None:
                comments.extend(file_comments(index, result, name, tip))
            unread = 0
            origins: dict[str, tuple[int, int]] = {}
            for origin in result.origins:
                if not origin.ai:
                    continue
                pending = origin.key not in read
                unread += pending
                if by_commit is not None:
                    sha = origin.key[0]
                    remaining, introduced = origins.get(sha, (0, 0))
                    origins[sha] = remaining + pending, introduced + 1
            if by_commit is not None and origins:
                by_commit[name] = origins
            total = len(result.origins)
            counts[name] = unread, total
            parent = name.rpartition("/")[0]
            while parent:
                n, length = counts.get(parent + "/", (0, 0))
                counts[parent + "/"] = n + unread, length + total
                parent = parent.rpartition("/")[0]
        if index and comments is not None:
            live = {comment["id"] for comment in comments}
            if missing is not None and isinstance(state, Snapshot) and index.anchors:
                missing.extend(missing_comments(index, live))
            comments.extend(item for number, item in index.saved.items() if number not in live)
        return counts


def source(
    name: str, state: View | None = None, *, removed: dict[int, Key] | None = None
) -> tuple[str, int | None, int]:
    path = Path(name)
    result = view_source(state, name) if state else parsed(name, git("rev-parse", "HEAD"))
    if isinstance(result, str):
        return f"<p>{result}</p>", None, 0
    text, origins = result
    read = decisions.read(review_path(), "removed" if removed is not None else "live")
    if not origins:
        return "<p>Empty file.</p>", 0, 0
    try:
        lexer = get_lexer_for_filename(path.name, stripnl=False)
    except ClassNotFound:
        lexer = TextLexer(stripnl=False)
    # Pygments escapes source and closes spans at line boundaries.
    colored = highlight(text + "\n", lexer, FORMAT).split("\n")[:-1]
    if len(colored) != len(origins):
        colored = escape(text).split("\n")
    rows = []
    count = 0
    for n, (origin, code) in enumerate(zip(origins, colored, strict=True), 1):
        sha, filename, original = origin.key
        local = not sha.strip("0")
        kind = "local" if local else ""
        label = "Local" if local else f'<span class="hash">{sha[:8]}</span>'
        title = (
            "Uncommitted change"
            if local
            else f"{origin.subject} · {sha} · {filename}:{original}"
        )
        badge = ""
        target = removed.get(n) if removed is not None else origin.key if origin.ai else None
        if target:
            marked = target in read
            count += not marked
            kind = "read" if marked else "ai"
            if removed is not None:
                kind += " removed"
                sha = target[0]
                label = f'<span class="hash">{sha[:8]}</span>'
                title = f"Deleted by {sha} · {name}:{n}"
            badge = (
                f'<button class="mark" aria-pressed="{str(marked).lower()}" '
                f'aria-label="Mark line {n} as read" aria-keyshortcuts="R" '
                'title="Click AI or ✓, or press R to toggle review. Select code for multiple lines."></button>'
            )
        rows.append(
            f'<div id="L{n}" class="line {kind}" data-sha="{sha}">'
            f'<span class="origin" title="{escape(title)}">{badge}{label}</span>'
            f'<a class="number" href="#L{n}">{n}</a><code>{code}</code></div>'
        )
    return "".join(rows), len(rows), count


@lru_cache(maxsize=2)
def history_records(head: bytes) -> list[str]:
    tip = head.decode().strip()
    log = git(
        "log",
        "--date-order",
        "--no-show-signature",
        "--encoding=UTF-8",
        "--format=%H %P%x00%cI%x00%an%x00%s",
        tip,
    )
    return log.decode(errors="replace").rstrip("\n").split("\n")


@lru_cache(maxsize=2)
def commit_graph(head: bytes) -> str:
    records = history_records(head)
    tip = head.decode().strip()
    # Walk backwards from HEAD. Reserve a lane until its parent appears,
    # keeping the first parent on the same lane whenever possible.
    lanes: list[str | None] = [tip]
    positions = {}
    edges = []
    nodes = []
    for index, record in enumerate(records):
        ids, timestamp, author, subject = record.split("\0", 3)
        sha, *parents = ids.split()
        lane = lanes.index(sha)
        # Several branches can converge on the same ancestor.
        lanes = [None if pending == sha else pending for pending in lanes]
        x, y = 20 + (len(records) - index - 1) * 32, 18 + lane * 24
        positions[sha] = x, y
        for i, parent in enumerate(parents):
            if i == 0:
                lanes[lane] = parent
            elif parent not in lanes:
                if None not in lanes:
                    lanes.append(None)
                lanes[lanes.index(None)] = parent
            edges.append((sha, parent, i == 0))
        kind = "ai-commit" if ai_subject(subject) else "other-commit"
        label = f"{sha[:8]} · {author} · {timestamp} · {subject}"
        nodes.append(
            f'<circle id="commit-{sha}" class="{kind}" cx="{x}" cy="{y}" r="6" '
            f'tabindex="-1" role="button" aria-controls="git" aria-label="{escape(label)}" '
            f'data-author="{escape(author)}" data-time="{timestamp}" data-parents="{" ".join(parents)}" '
            f'data-message="{escape(subject)}"/>'
        )

    paths = []
    for child, parent, first_parent in edges:
        x, y = positions[child]
        px, py = positions[parent]
        # Bend near the end that branches, leaving intervening nodes clear.
        if y == py:
            paths.append(f"M{px} {py}H{x}")
            continue
        bend = px + 16 if first_parent else x - 16
        paths.append(f"M{px} {py}H{bend - 12}c12 0 12 {y - py} 24 {y - py}H{x}")
    width = len(records) * 32 + 8
    height = max(y for _, y in positions.values()) + 18
    return (
        f'<svg width="{width}" height="{height}" aria-label="Commit history">'
        f'<path d="{"".join(paths)}"/>{"".join(reversed(nodes))}</svg>'
    )


def changed_files(sha: str, parents: str) -> list[dict[str, str]]:
    # Compare merges to their first parent. Keep paths relative to the review root.
    revisions = [parents.split()[0], sha] if parents else ["--root", sha]
    data = git(
        "diff-tree", "-r", "--no-commit-id", "--relative", "--name-status",
        "-M", "-z", *revisions, "--",
    )
    fields = iter(data.decode(errors="backslashreplace").split("\0")[:-1])
    changes = []
    for status in fields:
        path = next(fields)
        change = {"status": status[0], "path": path}
        if status.startswith(("R", "C")):
            change["from"] = path
            change["path"] = next(fields)
        changes.append(change)
    return changes


@lru_cache(maxsize=128)
def require_commit(head: bytes, sha: str) -> None:
    tip = head.decode().strip()
    if len(sha) != len(tip) or not re.fullmatch("[0-9a-f]+", sha):
        raise FileNotFoundError
    try:
        git("merge-base", "--is-ancestor", sha, tip)
    except subprocess.CalledProcessError as error:
        raise FileNotFoundError from error


def reader_history(head: bytes, sha: str) -> bytes:
    """Use HEAD normally. A shared guide can also supply a history tip.

    Recheck the library on fallback so deleting a guide revokes access even
    when the corresponding immutable Git data is still cached.
    """
    try:
        require_commit(head, sha)
        return head
    except FileNotFoundError:
        if len(sha) != len(head.strip()) or not re.fullmatch("[0-9a-f]+", sha):
            raise
    pins = {item["revision"] for item in guides.catalog(review_path(), repository_prefix())}
    for pin in ([sha] if sha in pins else pins):
        if len(pin) != len(sha) or not re.fullmatch("[0-9a-f]+", pin):
            continue
        tip = (pin + "\n").encode()
        try:
            require_commit(tip, sha)
        except FileNotFoundError:
            continue
        return tip
    raise FileNotFoundError


def commit_details(head: bytes, sha: str) -> dict[str, object]:
    require_commit(head, sha)
    data = git(
        "show", "-s", "--no-show-signature", "--encoding=UTF-8",
        "--format=%an <%ae>%x00%aI%x00%cn <%ce>%x00%cI%x00%P%x00%B", sha, "--",
    )
    fields = ("author", "authored", "committer", "committed", "parents", "message")
    values = data.decode(errors="replace").rstrip("\n").split("\0", 5)
    details = dict(zip(fields, values, strict=True))
    return {**details, "files": changed_files(sha, details["parents"])}


@lru_cache(maxsize=256)
def change_set(root: Path, sha: str) -> tuple[str, list[dict]]:
    parent = git("show", "-s", "--no-show-signature", "--format=%P", sha, "--").decode().split()
    first = parent[0] if parent else ""
    return first, changed_files(sha, first)


@lru_cache(maxsize=512)
def file_hunks(root: Path, sha: str, parent: str, name: str, old: str) -> list[worklist.Hunk]:
    paths = [name] if old == name else [old, name]
    return worklist.hunks(git(
        "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--relative",
        "-M", "--unified=0", parent, sha, "--", *paths,
    ))


class Removal(NamedTuple):
    commit: str
    parent: str
    name: str
    start: int
    count: int
    after: int
    new_name: str


@lru_cache(maxsize=4)
def removal_index(root: Path, head: bytes) -> tuple[list[Removal], list[str]]:
    """Deletions without replacement have no surviving origin to review."""
    result = []
    unavailable = []
    for record in history_records(head):
        ids, _, _, subject = record.split("\0", 3)
        sha, *parents = ids.split()
        if not ai_subject(subject) or not parents:
            continue
        parent, changes = change_set(root, sha)
        before = revision_view(root, head, parent)
        after = revision_view(root, head, sha)
        for change in changes:
            if change["status"] not in {"M", "D", "R"}:
                continue
            name = change["path"]
            old = change.get("from", name)
            if old not in before.names:
                continue
            deleted = change["status"] == "D"
            if not deleted and name not in after.names:
                continue
            if before.blobs[old][1] > PREVIEW_LIMIT or (
                not deleted and after.blobs[name][1] > PREVIEW_LIMIT
            ):
                unavailable.append(old)
                continue
            hunks = file_hunks(root, sha, parent, name, old)
            if not hunks and before.blobs[old][1] and (deleted or before.blobs[old] != after.blobs[name]):
                # A binary diff has no hunk headers. Do not report complete
                # coverage for an uninspectable deletion or replacement.
                unavailable.append(old)
            for hunk in hunks:
                if not hunk.new_count and hunk.old_count:
                    result.append(Removal(
                        sha, parent, old, hunk.old_start, hunk.old_count,
                        hunk.new_start, "" if deleted else name,
                    ))
    return result, unavailable


def removed_keys(item: Removal, prefix: str) -> dict[int, Key]:
    return {
        n: (item.commit, prefix + item.name, n)
        for n in range(item.start, item.start + item.count)
    }


def removals_for(state: View, name: str, commit: str) -> dict[int, Key]:
    if not isinstance(state, Revision) or name not in state.names:
        raise FileNotFoundError
    prefix = repository_prefix()
    keys = {}
    for item in removal_index(Path.cwd(), state.head)[0]:
        if (item.commit, item.parent, item.name) == (commit, state.version, name):
            keys.update(removed_keys(item, prefix))
    if not keys:
        raise FileNotFoundError
    return keys


def queue_data(state: Snapshot, lane: str) -> dict:
    """Read the committed snapshot so a local edit can't hide merged work."""
    if lane not in decisions.TABLES:
        raise FileNotFoundError
    root = Path.cwd()
    tip = state.head.decode().strip()
    path = review_path()
    warning = schema_warning(path)
    if warning:
        return {"warning": warning}
    version = review_version()
    read = decisions.read(path, lane)
    items = []
    unavailable = []
    if lane == "removed":
        prefix = repository_prefix()
        removals, skipped = removal_index(root, state.head)
        unavailable.extend(skipped)
        for item in removals:
            view = revision_view(root, state.head, item.parent)
            data = view_source(view, item.name)
            if isinstance(data, str):
                unavailable.append(item.name)
                continue
            parts = worklist.pack(item.name, data, removed_keys(item, prefix), read, removed_by=item.commit)
            for part in parts:
                part.update(rev=item.parent, after=item.after, newFile=item.new_name)
            items.extend(parts)
    else:
        view = revision_view(root, state.head, tip)

        def summarize(name):
            try:
                data = view_source(view, name)
                if isinstance(data, str):
                    return None
                targets = {n: o.key for n, o in enumerate(data.origins, 1) if o.ai}
                return worklist.pack(name, data, targets, read)
            except (OSError, subprocess.SubprocessError):
                return None

        names = sorted(view.names)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for name, parts in zip(names, pool.map(summarize, names), strict=True):
                if parts is None:
                    unavailable.append(name)
                else:
                    items.extend(parts)
    return {
        "head": tip, "lane": lane, "marks": version, "items": items,
        "unavailable": sorted(set(unavailable)),
        "activity": decisions.activity(path, workspace_id()),
    }


def document_data(state: View, name: str, removal: str) -> dict:
    if name not in state.names:
        raise FileNotFoundError
    removed = removals_for(state, name, removal) if removal else None
    body, count, pending = source(name, state, removed=removed)
    data = view_source(state, name)
    tip = state.version if isinstance(state, Revision) else state.head.decode().strip()
    comments = [] if isinstance(data, str) else file_comments(
        comment_index(review_path()), data, name, tip
    )
    return {"html": body, "total": count, "pending": pending, "comments": comments}


def decision(state: View, body: dict) -> int:
    """A client sends explicit visible line ranges, never arbitrary origin keys."""
    name, ranges, value = body["file"], body["ranges"], body["read"]
    removal = body.get("removal", "")
    if not (
        isinstance(name, str) and isinstance(removal, str) and type(value) is bool
        and isinstance(ranges, list) and ranges
    ):
        raise ValueError
    if name not in state.names or body.get("version") != state.version:
        raise decisions.Conflict("The file changed. Refresh to check the current lines.")
    if "head" in body and (
        body["head"] != state.head.decode().strip() or git("rev-parse", "HEAD") != state.head
    ):
        raise decisions.Conflict("HEAD changed. Refresh your queue before marking this section.")
    if isinstance(state, Snapshot) and (
        file_stamp(name) != state.stamps[name] or git("rev-parse", "HEAD") != state.head
        or name not in tracked_files(name)
    ):
        raise decisions.Conflict("The file changed. Refresh to check the current lines.")
    data = view_source(state, name)
    if isinstance(data, str):
        raise TypeError
    deleted = removals_for(state, name, removal) if removal else None
    keys = []
    last = 0
    for pair in ranges:
        if not (
            isinstance(pair, list) and len(pair) == 2 and all(type(n) is int for n in pair)
            and last < pair[0] <= pair[1] <= len(data.origins)
        ):
            raise ValueError
        first, last = pair
        for n in range(first, last + 1):
            if deleted is not None and n in deleted:
                keys.append(deleted[n])
            elif deleted is None and data.origins[n - 1].ai:
                keys.append(data.origins[n - 1].key)
            else:
                raise ValueError
    if isinstance(state, Snapshot) and file_stamp(name) != state.stamps[name]:
        raise decisions.Conflict("The file changed during review. Refresh and try again.")
    revision = state.version if isinstance(state, Revision) else ""
    return decisions.record(
        review_path(), workspace_id(), "removed" if removal else "live",
        name, revision, ranges[0][0], keys, value,
    )


def blob_lines(view: Revision, name: str) -> list[str]:
    if name not in view.names or view.blobs[name][1] > PREVIEW_LIMIT:
        raise FileNotFoundError
    content = git("cat-file", "blob", view.blobs[name][0])
    if b"\0" in content:
        raise FileNotFoundError
    # Match Git's LF-based numbering, including a final line without a newline.
    if not content:
        return []
    return [line.removesuffix(b"\r").decode(errors="replace")
            for line in content.removesuffix(b"\n").split(b"\n")]


def original_changes(state: View, name: str, lines: str, removal: str = "") -> list[dict]:
    if name not in state.names or not re.fullmatch(r"[0-9]{1,9}(,[0-9]{1,9}){0,99}", lines):
        raise FileNotFoundError
    root = Path.cwd()
    prefix = repository_prefix()
    data = view_source(state, name)
    if isinstance(data, str):
        raise FileNotFoundError
    removed = removals_for(state, name, removal) if removal else {}
    # Map original line numbers back to this snapshot, even after renames
    # and later insertions. A deletion is read in the unmodified parent.
    groups: dict[tuple[str, str], dict[int, int]] = {}
    for n in map(int, lines.split(",")):
        if not 1 <= n <= len(data.origins):
            raise FileNotFoundError
        if removal:
            if n not in removed:
                raise FileNotFoundError
            groups.setdefault((removal, name), {})[n] = n
        else:
            origin = data.origins[n - 1]
            sha, path, line = origin.key
            if not origin.ai or not path.startswith(prefix):
                continue
            groups.setdefault((sha, path.removeprefix(prefix)), {})[line] = n
    result = []
    for (sha, path), locations in groups.items():
        require_commit(state.head, sha)
        parent, changes = change_set(root, sha)
        change = next((c for c in changes if (
            c.get("from", c["path"]) if removal else c["path"]
        ) == path), None)
        if not change:
            continue
        new = change["path"]
        old = change.get("from", new)
        added = not parent or change["status"] == "A"
        deleted = change["status"] == "D"
        before = [] if added else blob_lines(revision_view(root, state.head, parent), old)
        after = [] if deleted else blob_lines(revision_view(root, state.head, sha), new)
        hunks = ([worklist.Hunk(0, 0, 1, len(after))] if added
                 else file_hunks(root, sha, parent, new, old))
        rows = worklist.patch_rows(hunks, before, after, set(locations), bool(removal))
        if rows:
            result.append({
                "commit": sha, "parent": parent, "file": "" if deleted else new,
                "oldFile": "" if added else old, "rows": rows, "locations": locations,
            })
    return result


def references(state: View, query: str, current: str) -> dict:
    """Literal search, constrained to regular previewable files in this snapshot."""
    if not isinstance(state, Revision) or not 1 <= len(query.strip()) <= 200 or re.search(r"[\0\r\n]", query):
        raise FileNotFoundError
    try:
        output = git(
            "grep", "--no-textconv", "-l", "-z", "-I", "-F", "-e", query,
            state.version, "--", ".",
        )
    except subprocess.CalledProcessError as error:
        if error.returncode != 1:
            raise
        output = b""
    names = [
        path.removeprefix(state.version + ":")
        for path in output.decode(errors="surrogateescape").split("\0") if path
    ]
    names = [name for name in names if name in state.names and state.blobs[name][1] <= PREVIEW_LIMIT]
    names.sort(key=lambda name: (name == current, worklist.category(name) != "Tests", name))
    matches = []
    for name in names[:40]:
        try:
            lines = blob_lines(state, name)
        except FileNotFoundError:
            continue
        found = [n for n, text in enumerate(lines, 1) if query in text]
        if found:
            matches.append({
                "file": name, "kind": worklist.category(name), "total": len(found),
                "hits": [[n, max(1, n - 4), lines[max(0, n - 5):n + 4]] for n in found[:8]],
            })
    return {"files": len(names), "matches": matches}


@lru_cache(maxsize=16)
def guide_revisions(base: str, head: bytes, separate: bool) -> list[str]:
    """Offer descendants, or the current side of a fork after a squash or rebase."""
    tip = head.decode().strip()
    if separate:
        try:
            base = git("merge-base", base, tip).decode().strip()
        except subprocess.CalledProcessError as error:
            if error.returncode == 1:  # No common history.
                return [tip]
            raise
        if base == tip:  # The publishing worktree is ahead of this one.
            return [tip]
    if base == tip:
        return []
    return git("rev-list", "--date-order", "--ancestry-path", f"{base}..{tip}").decode().splitlines()


@lru_cache(maxsize=64)
def guide_changes(before: str, after: str) -> list[worklist.Hunk]:
    return worklist.hunks(git(
        "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--unified=0",
        "--inter-hunk-context=0", before, after, "--",
    ))


@lru_cache(maxsize=16)
def guide_renames(root: Path, before: str, after: str) -> dict[str, str]:
    """Compare trees directly when a squash or rebase broke the ancestry path."""
    output = git(
        "diff", "--relative", "--name-status", "--diff-filter=R", "--no-ext-diff",
        "--no-textconv", "-M", "-z", before, after, "--", ".",
    )
    fields = iter(output.decode(errors="surrogateescape").split("\0")[:-1])
    return {old: new for _, old, new in zip(fields, fields, fields, strict=True)}


def guide_target(link: dict, original: Revision | None, view: Revision) -> tuple[str, dict]:
    name, first, last = link["file"], link["first"], link["last"]
    if original is None:
        # The document outlives the Git objects. Never apply its line numbers
        # to another snapshot without the original source for comparison.
        if name not in view.names:
            return "", {"issue": "File unavailable at HEAD."}
        return name, {"issue": "Original unavailable. Select lines manually at HEAD."}
    if name not in original.names:
        return "", {"issue": "File unavailable at the original commit."}
    if original.head != view.head:
        name = guide_renames(Path.cwd(), original.version, view.version).get(name, name)
        if name not in view.names:
            return "", {"issue": "File unavailable at this commit."}
    elif view.version != original.version:
        # Follow history even if an unrelated file now occupies the old name.
        name, removed = path_history(Path.cwd(), original.version, view.version, name)
        if removed or name not in view.names:
            return "", {"issue": "File removed or moved outside this directory."}
    data = view_source(view, name)
    if isinstance(data, str):
        return name, {"issue": data}
    if not first:
        return name, {}
    if original.version == view.version:
        return name, {"focus": [first, last]}
    prior = view_source(original, link["file"])
    if isinstance(prior, str) or last > len(prior.origins):
        return name, {"issue": "Original passage unavailable."}
    before = original.blobs[link["file"]][0]
    after = view.blobs[name][0]
    # A revert can restore identical bytes under new blame identities.
    changes = [] if before == after else guide_changes(before, after)
    return name, guides.remap(first, last, prior, data, changes)


def guide_stop(state: Snapshot, number: int, step: int, at: str) -> tuple[View, str | None, dict]:
    """Resolve one stop against the same snapshot the regular reader displays."""
    if schema_warning(review_path()):
        return state, None, {"problem": "Check the review database before opening a guide."}
    try:
        prefix = repository_prefix()
        guide = guides.get(review_path(), prefix, number)
    except FileNotFoundError:
        return state, None, {"missing": number, "problem": "This guide is no longer available in this directory."}
    document = json.loads(guide["document"])
    folder = document.get("prefix", "").removeprefix(prefix)
    for link in document["links"]:
        link["file"] = folder + link["file"]
    if not 1 <= step <= len(document["links"]):
        return state, None, {"problem": "This step no longer exists. Reopen the guide."}
    base = guide["revision"]
    head = state.head.decode().strip()
    try:
        original = revision_view(Path.cwd(), reader_history(state.head, base), base)
    except FileNotFoundError:
        original = None
        view = revision_view(Path.cwd(), state.head, head)
        later = [head]
        notice = f"Git cannot find the original commit {base[:8]}. Showing files at HEAD without selecting lines."
    else:
        separate = original.head != state.head
        later = guide_revisions(base, state.head, separate)
        view = original
        notice = "The original commit is outside this branch’s history." if separate else ""
        if at and at != base:
            if at in later:
                view = revision_view(Path.cwd(), state.head, at)
            else:
                notice = "Requested revision unavailable. Showing the original commit."
    name, target = guide_target(document["links"][step - 1], original, view)
    return view, name, {
        "id": number, "workspace": guide["workspace"], "edition": guide["edition"],
        "title": guide["title"], "step": step,
        "base": base, "head": head, "later": later, "notice": notice, "unavailable": original is None, **document,
        "focus": None, "candidate": None, "near": None, "issue": "", **target,
    }


def guide_page(state: Snapshot, number: int, step: int, at: str = "") -> str:
    view, name, guide = guide_stop(state, number, step, at)
    if isinstance(view, Revision) and view.head != state.head:
        # The graph follows the pin, so it lacks the commit titles from
        # this worktree that the reader needs in the revision picker.
        choices = set(guide["later"])
        guide["subjects"] = {}
        for record in history_records(state.head):
            sha = record.partition(" ")[0]
            if sha in choices:
                guide["subjects"][sha] = record.rpartition("\0")[2]
    return page(name, view, "guide", guide)


def guide_passage(state: Snapshot, number: int, step: int, at: str = "", current: str = "") -> dict:
    """Swap just the source pane when following a link in an open document."""
    marks = review_version()
    view, name, guide = guide_stop(state, number, step, at)
    if not name:
        return {"reload": True}
    data = {k: guide[k] for k in ("edition", "focus", "candidate", "near", "issue")}
    data.update(file=name, version=view.version, marks=marks)
    # If the client still has this version and these marks, reuse the reader.
    if name != current:
        html, total, unread = source(name, view)
        data.update(html=html, total=total, pending=unread)
    return data


def page(
    selected: str | None, state: View | None = None, panel: str = "files", guide: dict | None = None
) -> str:
    state = state or snapshot()
    names = list(state.names)
    revision = state.version if isinstance(state, Revision) else ""
    if panel == "review" or (panel == "guide" and selected == ""):
        selected = ""
    elif selected is None:
        selected = "README.md" if "README.md" in names else min(names, default="")
    elif selected not in names:
        raise FileNotFoundError
    marks = review_version()
    warning = schema_warning(review_path())
    try:
        content, total, count = (
            source(selected, state)
            if selected
            else ("<p>Finding changes to review…</p>" if panel == "review"
                  else "<p>File unavailable. Choose another guide link.</p>" if guide and guide.get("issue")
                  else "<p>No tracked files here.</p>", 0, 0)
        )
    except sqlite3.Error:
        if not warning:
            raise
        content, total, count = "<p>Could not read review marks.</p>", None, 0
    parent, _, leaf = selected.rpartition("/")
    prefix = repository_prefix()
    return PAGE.substitute(
        panel=panel if panel in {"files", "git", "comments", "review", "session", "guide"} else "files",
        guide=escape(json.dumps(guide)),
        guide_list=escape(json.dumps([] if warning else guides.catalog(review_path(), prefix))),
        workspace=workspace_id(),
        prefix=escape(prefix),
        head=(guide or {}).get("head", state.head.decode().strip()),
        version=state.version,
        marks=marks,
        schema_alert=f'<div id="schema-alert" role="alert">{escape(warning)}</div>' if warning else "",
        root=escape(Path.cwd().name),
        branch=revision[:8] if isinstance(state, Revision) else escape(state.branch or "Detached HEAD"),
        revision=revision,
        working_link=f'<a id="working" href="?{urlencode({"prefer": selected, "view": "files"})}">Working tree</a>' if revision else "",
        tree=tree(names, selected, revision=revision),
        parent=escape(parent.replace("/", " / ") + " / " if parent else ""),
        leaf=escape(leaf or "Source Reviewer"),
        total=f"{total} line" + ("" if total == 1 else "s")
        if total is not None
        else "",
        count=count,
        lines=total or 0,
        hidden="hidden" if total is None else "",
        content=content,
        graph=commit_graph(state.head),
    )


def mark(
    name: str,
    line: int,
    key: list,
    read: bool,
    selection: list[int] | None = None,
    version: str | None = None,
    state: View | None = None,
) -> bool:
    """Validate the clicked origin and any selected range before writing."""
    state = state or snapshot()
    # A click can arrive during the event debounce window.
    if name not in state.names:
        return False
    if isinstance(state, Snapshot) and (
        file_stamp(name) != state.stamps[name]
        or git("rev-parse", "HEAD") != state.head
        or name not in tracked_files(name)
    ):
        return False
    data = view_source(state, name)
    if isinstance(data, str) or not 1 <= line <= len(data.origins):
        return False
    origin = data.origins[line - 1]
    if not origin.ai or list(origin.key) != key:
        return False
    keys = [origin.key]
    if selection is not None:
        first, last = selection
        if not 1 <= first <= line <= last <= len(data.origins):
            return False
        # One origin only authenticates the clicked line. A selection also
        # requires the snapshot used to render all the other lines.
        if state.version != version or (
            isinstance(state, Snapshot) and stamp(Path(name)) != state.stamps[name]
        ):
            return False
        keys = [o.key for o in data.origins[first - 1 : last] if o.ai]
    # A pre-update tab can still submit the old clicked-origin protocol.
    # Record the exact difference in the same journal as current clients.
    path = review_path()
    existing = read_marks(path)
    changed = [item for item in keys if (item in existing) != read]
    if changed:
        revision = state.version if isinstance(state, Revision) else ""
        decisions.record(path, workspace_id(), "live", name, revision, line, changed, read)
    return True


class ReviewServer(ThreadingHTTPServer):
    state: Snapshot

    def run(self) -> None:
        path = review_path()
        if warning := schema_warning(path):
            print(f"Warning: {warning}\nDatabase: {path}", file=sys.stderr)
        with closing(updates()) as events:
            self.state = next(events)
            worker = Thread(target=self.serve_forever)
            worker.start()
            try:
                print(
                    f"Serving {Path.cwd()} at http://127.0.0.1:{self.server_port}/",
                    flush=True,
                )
                for state in events:
                    self.state = state
            finally:
                self.shutdown()
                worker.join()


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        if code != 200 or self.path.partition("?")[0] != "/version":
            super().log_request(code, size)

    def local_host(self) -> bool:
        port = self.connection.getsockname()[1]
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_POST(self) -> None:
        if self.path not in (
            "/review", "/decision", "/undo", "/comments", "/comments/status",
            "/comments/edit", "/comments/delete", "/comments/important", "/comments/link",
            "/guides/delete",
        ):
            self.send_error(404)
            return
        if (
            not self.local_host()
            or self.headers.get("Origin") != f"http://{self.headers.get('Host')}"
            or self.headers.get_content_type() != "application/json"
        ):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise TypeError
            assert isinstance(self.server, ReviewServer)
            revision = body.get("rev", "")
            if not isinstance(revision, str):
                raise TypeError
            state = self.server.state
            if revision:
                state = revision_view(Path.cwd(), reader_history(state.head, revision), revision)
            previous = review_version()
            if self.path in ("/decision", "/undo", "/guides/delete"):
                if warning := schema_warning(review_path()):
                    raise decisions.Conflict(warning)
                if self.path == "/guides/delete":
                    if body["workspace"] != workspace_id() or not guides.remove(
                        review_path(), repository_prefix(), body["id"], body["edition"]
                    ):
                        raise decisions.Conflict("This guide changed or was deleted. Refresh the library.")
                    self.respond("application/json", json.dumps({"marks": review_version(), "previous": previous}))
                    return
                if self.path == "/decision":
                    action = {"id": decision(state, body)}
                else:
                    action = decisions.undo(review_path(), workspace_id(), body["id"])
                self.respond("application/json", json.dumps({
                    "marks": review_version(), "previous": previous, "action": action,
                    "activity": decisions.activity(review_path(), workspace_id()),
                }))
                return
            if self.path.startswith("/comments"):
                if self.path == "/comments/status":
                    saved = resolve_comment(body["id"], body["resolved"], body.get("original"))
                elif self.path == "/comments/important":
                    saved = set_important(state, body)
                elif self.path == "/comments/link":
                    saved = link_comment(state, body)
                elif self.path == "/comments/delete":
                    saved = delete_comment(body["id"], body["original"])
                elif self.path == "/comments/edit":
                    saved = edit_comment(body["id"], body["original"], body["text"])
                else:
                    saved = add_comment(state, body)
                if not saved:
                    self.send_error(409, "Selected lines changed")
                    return
                self.respond("application/json", json.dumps({"marks": review_version(), "previous": previous}))
                return
            name, line, key, read = (
                body["file"],
                body["line"],
                body["origin"],
                body["read"],
            )
            if not (
                isinstance(name, str)
                and type(line) is int
                and isinstance(key, list)
                and type(read) is bool
            ):
                raise ValueError
            selection = body.get("selection")
            if selection is not None and not (
                isinstance(selection, list)
                and len(selection) == 2
                and all(type(n) is int for n in selection)
            ):
                raise ValueError
            if not mark(
                name, line, key, read, selection, body.get("version"), state
            ):
                self.send_error(409, "Line attribution changed")
                return
            self.respond("application/json", json.dumps({"marks": review_version()}))
        except decisions.Conflict as error:
            self.respond("application/json", json.dumps({"error": str(error)}), 409)
        except (ValueError, TypeError, KeyError, FileNotFoundError):
            self.send_error(400)
        except (OSError, sqlite3.Error, subprocess.SubprocessError):
            self.send_error(500, "Could not save review data")

    def do_GET(self) -> None:
        if not self.local_host():
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path in ASSETS:
            mime, body = ASSETS[url.path]
        elif url.path in (
            "/", "/counts", "/version", "/commit", "/comments/context",
            "/queue", "/document", "/delta", "/references", "/activity", "/guides",
        ):
            try:
                assert isinstance(self.server, ReviewServer)
                state = self.server.state
                query = parse_qs(url.query)
                revision = query.get("rev", [""])[0]
                if revision:
                    state = revision_view(Path.cwd(), reader_history(state.head, revision), revision)
                name = query.get("file", [""])[0]
                removal = query.get("removal", [""])[0]
                mime = "application/json"
                if "guide" in query and (url.path == "/guides" or
                                         (url.path == "/" and query.get("view") == ["guide"])):
                    number = query["guide"][0]
                    step = query.get("step", ["1"])[0]
                    at = query.get("at", [""])[0]
                    if (not re.fullmatch("[1-9][0-9]{0,18}", number) or int(number) >= 2**63
                            or not re.fullmatch("[1-9][0-9]{0,5}", step)):
                        raise FileNotFoundError
                    if url.path == "/guides":
                        body = json.dumps(guide_passage(self.server.state, int(number), int(step), at, name))
                    else:
                        mime = "text/html"
                        body = guide_page(self.server.state, int(number), int(step), at)
                elif url.path == "/queue":
                    body = json.dumps(queue_data(self.server.state, query.get("lane", ["live"])[0]))
                elif url.path == "/guides":
                    body = json.dumps(guides.catalog(review_path(), repository_prefix()))
                elif url.path == "/document":
                    body = json.dumps(document_data(state, name, removal))
                elif url.path == "/delta":
                    body = json.dumps(original_changes(state, name, query.get("lines", [""])[0], removal))
                elif url.path == "/references":
                    body = json.dumps(references(state, query.get("q", [""])[0], name))
                elif url.path == "/activity":
                    body = json.dumps(decisions.activity(review_path(), workspace_id()))
                elif url.path == "/version":
                    name = query.get("file", [""])[0]
                    mime, body = (
                        "application/json",
                        json.dumps(
                            {
                                "version": state.version,
                                "head": state.head.decode().strip(),
                                "branch": self.server.state.branch,
                                "exists": name in state.names,
                                "marks": review_version(),
                            }
                        ),
                    )
                elif url.path == "/commit":
                    sha = query.get("sha", [""])[0]
                    mime, body = "application/json", json.dumps(commit_details(reader_history(state.head, sha), sha))
                elif url.path == "/comments/context":
                    raw_id = query.get("id", [""])[0]
                    if not re.fullmatch("[0-9]{1,19}", raw_id):
                        raise FileNotFoundError
                    target = query.get("compare", [""])[0]
                    sections = comment_context(
                        self.server.state, int(raw_id), target, expanded=query.get("more") == ["1"],
                        original=query.get("original") == ["1"],
                    )
                    mime, body = "application/json", json.dumps(sections)
                elif url.path == "/counts":
                    by_commit: CommitCounts = {}
                    comments = []
                    missing = []
                    counts = tree_counts(state, by_commit=by_commit, comments=comments, missing=missing)
                    prefix = repository_prefix()
                    mime, body = "application/json", json.dumps(
                        {"counts": counts, "byCommit": by_commit,
                         "comments": comments, "prefix": prefix, "missing": missing}
                    )
                else:
                    mime = "text/html"
                    selected = query.get("file", [None])[0]
                    preferred = query.get("prefer", [None])[0]
                    if not selected and preferred in state.names:
                        selected = preferred
                    panel = query.get("view", [""])[0]
                    if not panel:
                        panel = "files" if selected or revision or preferred else "review"
                    if panel == "review" and revision:
                        panel = "files"
                    body = page(selected, state, panel)
            except FileNotFoundError:
                self.send_error(404, "File not found in this directory")
                return
            except (subprocess.SubprocessError, OSError, sqlite3.Error):
                self.send_error(500, "Could not read Git history for this file")
                return
        else:
            self.send_error(404)
            return
        self.respond(mime, body)

    def respond(self, mime: str, body: str, status: int = 200) -> None:
        data = body.encode(errors="replace")
        self.send_response(status)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # The browser can cancel a comparison when moving to the next comment.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        inside = git("rev-parse", "--is-inside-work-tree").strip()
    except (OSError, subprocess.SubprocessError):
        inside = b"false"
    if inside != b"true":
        parser.error("Run from inside a Git working tree.")
    with ReviewServer(("127.0.0.1", args.port), Handler) as server:
        try:
            server.run()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
