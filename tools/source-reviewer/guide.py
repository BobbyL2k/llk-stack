# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py>=4.2,<5", "pygments>=2.19,<3", "watchfiles>=1.1,<2"]
# ///
"""Publish Markdown reading guides to the Source Reviewer library shared by linked worktrees."""

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

import guides
import server

MAX_BYTES = 256 * 1024
MAX_STEPS = 512


def destination(href: str) -> tuple[str, int, int]:
    name, sep, fragment = href.partition("#")
    if "?" in name:
        raise ValueError("use a local path without a query string")
    name = unquote(name, errors="strict").removeprefix("./")
    if (not name or re.match(r"^[a-zA-Z][\w+.-]*:", name) or "\\" in name
            or any(part in ("", ".", "..") for part in name.split("/"))
            or any(ord(c) < 32 for c in name)):
        raise ValueError("use a path relative to the review directory")
    if not sep:
        return name, 0, 0
    match = re.fullmatch(r"L([1-9][0-9]{0,8})(?:-L?([1-9][0-9]{0,8}))?", fragment)
    if not match:
        raise ValueError("expected #L12 or #L12-L24")
    first = int(match[1])
    last = int(match[2] or first)
    if last < first:
        raise ValueError("the line range runs backwards")
    return name, first, last


def plain_text(node: SyntaxTreeNode) -> str:
    return "".join(c.content for c in node.walk() if c.type in {"text", "code_inline"}).strip()


def compile_guide(markdown: str, view: server.Revision, title: str = "") -> tuple[str, dict]:
    """Store text and structural tokens, never HTML or authored URLs."""
    if "\0" in markdown or len(markdown.encode()) > MAX_BYTES:
        raise ValueError("Guides must be UTF-8 text up to 256 KiB.")
    root = SyntaxTreeNode(MarkdownIt("commonmark", {"html": False}).parse(markdown))
    if not title:
        title = next((plain_text(n) for n in root.children if n.tag == "h1"), "")
    title = title.strip()
    if not 1 <= len(title) <= 140 or not title.isprintable():
        raise ValueError("Supply a # heading or --title with 1 to 140 printable characters.")
    links = []
    errors = []
    lengths = {}

    def stop(node: SyntaxTreeNode, line: int) -> int:
        if len(links) >= MAX_STEPS:
            raise ValueError(f"Use at most {MAX_STEPS} links per guide.")
        href = str(node.attrGet("href") or "")
        try:
            name, first, last = destination(href)
            if not plain_text(node):
                raise ValueError("supply a readable link label")
            if name not in view.names:
                raise ValueError(f"no regular file at commit {view.version[:12]}")
            if name not in lengths:
                try:
                    lengths[name] = len(server.blob_lines(view, name))
                except FileNotFoundError as error:
                    raise ValueError("binary file or larger than 1 MiB") from error
            if last > lengths[name]:
                raise ValueError(f"file has only {lengths[name]} lines at commit {view.version[:12]}")
            links.append({"file": name, "first": first, "last": last})
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            errors.append(f"Line {line}, {href!r}: {error}")
        return len(links) - 1

    def content(node: SyntaxTreeNode, line: int = 1) -> list:
        result = []
        for child in node.children:
            start = child.map[0] + 1 if child.map else line
            if child.type == "inline" or child.hidden:
                result.extend(content(child, start))
            elif child.type == "text":
                result.append(child.content)
            elif child.type in ("softbreak", "hardbreak"):
                result.append(" " if child.type == "softbreak" else {"tag": "br"})
                line += 1
            elif child.type in ("code_inline", "code_block", "fence"):
                result.append({"tag": "code" if child.type == "code_inline" else "pre", "children": [child.content]})
            elif child.type == "image":
                errors.append(f"Line {start}: images are unsupported. Use a link to source code.")
            elif child.type == "link":
                result.append({"tag": "a", "index": stop(child, start), "children": content(child, start)})
            else:
                result.append({"tag": child.tag, "children": content(child, start)})
        return result

    nodes = content(root)
    if errors:
        raise ValueError("\n".join(errors))
    if not links:
        raise ValueError("Include at least one Markdown code link, such as [entry point](src/app.py#L10-L20).")
    # Links are relative to the publication folder, even when the guide is
    # later read from the root of a different worktree.
    return title, {"prefix": server.repository_prefix(), "nodes": nodes, "links": links}


def source_view(rev: str) -> server.Revision:
    try:
        sha = server.git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
        return server.revision_view(Path.cwd(), server.git("rev-parse", "HEAD"), sha)
    except (subprocess.SubprocessError, FileNotFoundError) as error:
        raise ValueError(f"{rev!r} must be a commit reachable from HEAD.") from error


def working_tree_warning(revision: str) -> str:
    # Even a validation-only command should leave the user's index untouched.
    status = server.git("--no-optional-locks", "status", "--porcelain=v1", "-z", "--no-renames",
                        "--untracked-files=normal", "--", ".")
    codes = [entry[:2] for entry in status.split(b"\0") if entry]
    if not codes:
        return ""
    changes = []
    if any(code[:1] not in (b" ", b"?") for code in codes):
        changes.append("staged")
    if any(code[1:] not in (b" ", b"?") for code in codes):
        changes.append("unstaged")
    if b"??" in codes:
        changes.append("untracked")
    return (f"Dirty working tree ({', '.join(changes)}). This guide uses commit {revision[:12]} "
            "and excludes local changes. Check line numbers against that commit.")


def read_document(file: str) -> str:
    if file == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with Path(file).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Guides must be at most 256 KiB.")
    return raw.decode("utf-8-sig")


def arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Run in the worktree containing the source commit. Links such as path/to/file#L10-L20 "
        "are relative to the current directory. No running server is needed."
    ))
    add = parser.add_subparsers(required=True).add_parser("add", help="publish a new guide")
    add.add_argument("file", nargs="?", default="-", help="Markdown path or - for stdin (default)")
    add.add_argument("--title", default="", help="override the first # heading")
    add.add_argument("--rev", default="HEAD", help="reachable commit (default: HEAD)")
    add.add_argument("--port", type=int, default=8765, help="server port for the printed URL")
    add.add_argument("--dry-run", action="store_true", help="validate the proposed guide without saving it")
    add.add_argument("--json", action="store_true", help="print structured output")
    return parser


def run(args: argparse.Namespace) -> None:
    if server.git("rev-parse", "--is-inside-work-tree").strip() != b"true":
        raise ValueError("Run inside a Git working tree.")
    if not 1 <= args.port <= 65535:
        raise ValueError("Invalid port.")
    markdown = read_document(args.file)
    view = source_view(args.rev)
    revision = view.version
    warning = working_tree_warning(revision)
    if warning:
        print(f"Warning: {warning}", file=sys.stderr)
    title, document = compile_guide(markdown, view, args.title)
    steps = len(document["links"])
    result = {
        "title": title, "revision": revision, "steps": steps,
        "links": document["links"], "warnings": [warning] if warning else [],
    }
    if not args.dry_run:
        path = server.review_path()
        if warning := server.schema_warning(path):
            raise ValueError(warning)
        number = guides.publish(path, server.workspace_id(), title, revision, markdown, document)
        result.update(id=number, url=f"http://127.0.0.1:{args.port}/?view=guide&guide={number}")
    if args.json:
        print(json.dumps(result))
        return
    label = "Valid guide" if args.dry_run else f"Guide #{result['id']}"
    print(f"{label} · {title} · {steps} link{'s' if steps != 1 else ''} · commit {revision[:12]}")
    if args.dry_run:
        for index, target in enumerate(document["links"], 1):
            first, last = target["first"], target["last"]
            span = (f":{first}" if first else "") + (f"-{last}" if last != first else "")
            print(f"  {index}. {target['file']}{span}")
    else:
        print(result["url"])


if __name__ == "__main__":
    cli = arguments()
    try:
        run(cli.parse_args())
    except (OSError, ValueError, sqlite3.Error) as error:
        cli.error(str(error))
    except subprocess.SubprocessError as error:
        cli.error("Git could not read this checkout. Run inside a working tree with a commit. " + str(error))
