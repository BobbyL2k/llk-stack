# /// script
# requires-python = ">=3.12"
# dependencies = ["pygments>=2.19,<3", "watchfiles>=1.1,<2"]
# ///
"""Browse the current Git directory with line-level review markers."""

import argparse
import codecs
import json
import os
import re
import sqlite3
import subprocess
from collections.abc import Generator
from contextlib import closing
from functools import lru_cache
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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

HERE = Path(__file__).parent
PAGE = Template((HERE / "index.html").read_text())
FORMAT = HtmlFormatter(nowrap=True, style="friendly")
ASSETS = {
    "/icon.svg": (
        "image/svg+xml",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#2857ca"/><path d="M12 10l-6 6 6 6m8-12 6 6-6 6m-6 2 4-16" stroke="white" stroke-width="2" fill="none"/></svg>',
    ),
    "/style.css": (
        "text/css",
        FORMAT.get_style_defs(".source") + (HERE / "style.css").read_text(),
    ),
    "/review.js": ("text/javascript", (HERE / "review.js").read_text()),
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


def read_marks(path: Path) -> set[Key]:
    if not path.exists():
        return set()
    with closing(sqlite3.connect(path)) as db:
        # A concurrent first writer may still be creating the table.
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='marks'").fetchone():
            return set()
        return set(db.execute("SELECT sha, path, line FROM marks"))


def set_read(path: Path, keys: list[Key], value: bool) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS marks (
                sha TEXT, path TEXT, line INTEGER,
                PRIMARY KEY (sha, path, line)
            ) WITHOUT ROWID
        """)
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
    if path.stat().st_size > 1024 * 1024:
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


@lru_cache(maxsize=256)
def historical_source(root: Path, sha: str, name: str, oid: str, size: int) -> Blame | str:
    if size > 1024 * 1024:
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


type CommitCounts = dict[str, dict[str, tuple[int, int]]]


def tree_counts(
    state: View | None = None, *, by_commit: CommitCounts | None = None
) -> dict[str, tuple[int, int]]:
    with scan_lock:
        state = state or snapshot()
        read = read_marks(review_path())
        counts = {}
        for name in state.names:
            try:
                result = view_source(state, name, counting=True)
            except (OSError, subprocess.SubprocessError):
                continue
            if isinstance(result, str):
                continue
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
        return counts


def source(name: str, state: View | None = None) -> tuple[str, int | None, int]:
    path = Path(name)
    result = view_source(state, name) if state else parsed(name, git("rev-parse", "HEAD"))
    if isinstance(result, str):
        return f"<p>{result}</p>", None, 0
    text, origins = result
    read = read_marks(review_path())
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
        if origin.ai:
            marked = origin.key in read
            count += not marked
            kind = "read" if marked else "ai"
            key = escape(json.dumps(origin.key))
            badge = (
                f'<button class="mark" data-origin="{key}" aria-pressed="{str(marked).lower()}" '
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
def commit_graph(head: bytes) -> str:
    tip = head.decode().strip()
    log = git(
        "log",
        "--date-order",
        "--no-show-signature",
        "--encoding=UTF-8",
        "--format=%H %P%x00%cI%x00%an%x00%s",
        tip,
    )
    records = log.decode(errors="replace").rstrip("\n").split("\n")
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
            f'data-author="{escape(author)}" data-time="{timestamp}" '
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


def page(selected: str | None, state: View | None = None) -> str:
    state = state or snapshot()
    names = list(state.names)
    revision = state.version if isinstance(state, Revision) else ""
    if selected is None:
        selected = "README.md" if "README.md" in names else min(names, default="")
    elif selected not in names:
        raise FileNotFoundError
    marks = review_version()
    content, total, count = (
        source(selected, state)
        if selected
        else ("<p>No tracked files here.</p>", 0, 0)
    )
    parent, _, leaf = selected.rpartition("/")
    return PAGE.substitute(
        version=state.version,
        marks=marks,
        root=escape(Path.cwd().name),
        branch=revision[:8] if isinstance(state, Revision) else escape(state.branch or "Detached HEAD"),
        revision=revision,
        working_link=f'<a id="working" href="?{urlencode({"prefer": selected})}">Working tree</a>' if revision else "",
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
    set_read(review_path(), keys, read)
    return True


class ReviewServer(ThreadingHTTPServer):
    state: Snapshot

    def run(self) -> None:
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
        if self.path != "/review":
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
            assert isinstance(self.server, ReviewServer)
            revision = body.get("rev", "")
            if not isinstance(revision, str):
                raise ValueError
            state = self.server.state
            if revision:
                state = revision_view(Path.cwd(), state.head, revision)
            if not mark(
                name, line, key, read, selection, body.get("version"), state
            ):
                self.send_error(409, "Line attribution changed")
                return
            self.respond("application/json", json.dumps({"marks": review_version()}))
        except (ValueError, TypeError, KeyError, FileNotFoundError):
            self.send_error(400)
        except (OSError, sqlite3.Error, subprocess.SubprocessError):
            self.send_error(500, "Could not save read mark")

    def do_GET(self) -> None:
        if not self.local_host():
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path in ASSETS:
            mime, body = ASSETS[url.path]
        elif url.path in ("/", "/counts", "/version", "/commit"):
            try:
                assert isinstance(self.server, ReviewServer)
                state = self.server.state
                query = parse_qs(url.query)
                revision = query.get("rev", [""])[0]
                if revision:
                    state = revision_view(Path.cwd(), state.head, revision)
                if url.path == "/version":
                    name = query.get("file", [""])[0]
                    mime, body = (
                        "application/json",
                        json.dumps(
                            {
                                "version": state.version,
                                "exists": name in state.names,
                                "marks": review_version(),
                            }
                        ),
                    )
                elif url.path == "/commit":
                    sha = query.get("sha", [""])[0]
                    mime, body = "application/json", json.dumps(commit_details(state.head, sha))
                elif url.path == "/counts":
                    by_commit: CommitCounts = {}
                    counts = tree_counts(state, by_commit=by_commit)
                    mime, body = "application/json", json.dumps(
                        {"counts": counts, "byCommit": by_commit}
                    )
                else:
                    mime = "text/html"
                    selected = query.get("file", [None])[0]
                    preferred = query.get("prefer", [None])[0]
                    if not selected and preferred in state.names:
                        selected = preferred
                    body = page(selected, state)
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

    def respond(self, mime: str, body: str) -> None:
        data = body.encode(errors="replace")
        self.send_response(200)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)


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
