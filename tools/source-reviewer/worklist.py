"""Build small reading units. No marks or source text are stored here."""

import ast
import hashlib
import re
import warnings
from bisect import bisect_right
from pathlib import PurePosixPath
from typing import NamedTuple

# A section should fit on a laptop with some neighboring code still visible.
MAX_SPAN = 24
MAX_GAP = 5


class Boundary(NamedTuple):
    line: int
    title: str
    symbol: str = ""


class Section(NamedTuple):
    first: int
    last: int
    title: str
    symbol: str


def category(name: str) -> str:
    path = PurePosixPath(name.lower())
    if ({"tests", "test", "__tests__", "spec", "specs"} & set(path.parts)
            or path.name.startswith("test_")
            or re.search(r"(\.test|\.spec|_test|_spec)\.", path.name)):
        return "Tests"
    if path.suffix in {".md", ".mdx", ".rst", ".txt", ".adoc"} or path.stem in {
        "readme", "changelog", "license", "authors",
    }:
        return "Docs"
    if path.suffix in {".json", ".yml", ".yaml", ".toml", ".ini", ".xml", ".lock",
                       ".cfg", ".conf", ".csv", ".properties"} or path.name.startswith("."):
        return "Config"
    return "Source"


def python_boundaries(text: str) -> tuple[list[Boundary], set[int]]:
    # Parse untrusted code for labels only. A syntax error must never hide work.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        module = ast.parse(text)
    result = []

    def visit(body, prefix=""):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                result.append(Boundary(start, prefix + node.name, node.name))
                if isinstance(node, ast.ClassDef):
                    visit(node.body, prefix + node.name + ".")

    visit(module.body)
    breaks = {
        node.end_lineno for node in ast.walk(module)
        if isinstance(node, ast.stmt) and node.end_lineno is not None
    }
    return result, breaks


DEFINITION = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:pub\s+)?(?:async\s+)?"
    r"(?:function\*?|class|def|fn|interface|struct|enum|type|trait|func(?:\s+\([^)]+\))?)"
    r"\s+([\w$]+)"
)
ARROW = re.compile(r"^(?:export\s+)?(?:const|let)\s+([\w$]+)\s*=\s*(?:async\s*)?[^;]*=>")


def boundaries(name: str, text: str, lines: list[str]) -> tuple[list[Boundary], set[int]]:
    suffix = PurePosixPath(name).suffix.lower()
    if suffix in {".py", ".pyi"}:
        try:
            return python_boundaries(text)
        except (SyntaxError, ValueError, RecursionError, OverflowError):
            pass
    result = []
    fence = ""
    for n, line in enumerate(lines, 1):
        if suffix in {".md", ".mdx"}:
            if line.startswith(("\x60\x60\x60", "~~~")):
                fence = "" if line.startswith(fence) and fence else line[:3]
            elif not fence and (heading := re.match(r"^#{1,6}\s+(.+)", line)):
                result.append(Boundary(n, heading[1].strip()[:96]))
        elif suffix in {".css", ".scss"} and line and not line[0].isspace() and "{" in line:
            result.append(Boundary(n, line.partition("{")[0].strip()[:80]))
        elif match := DEFINITION.match(line) or ARROW.match(line):
            result.append(Boundary(n, match[1], match[1]))
    return result, set()


def describe(lines: list[str], start: int, end: int) -> str:
    for n in range(start - 1, end):
        line = lines[n].strip()
        if line.startswith(('"""', "'''")):
            return "Module overview"
        if line.startswith(("from ", "import ", "use ", "#include ")):
            return "Imports"
        if line and line not in {"{", "}", "};", "[", "]"}:
            title = line.strip("\x60#* /\"'")
            return title[:60].rsplit(" ", 1)[0] + "…" if len(title) > 64 else title or "File overview"
    return "Spacing"


def sections(name: str, text: str, numbers: list[int]) -> list[Section]:
    """Partition sorted target lines once, independently of read state.

    Prefer function and heading boundaries, then blank lines. Join small slices
    of neighboring changes without including long stretches of context.
    """
    if not numbers:
        return []
    lines = text.split("\n")
    labels, breaks = boundaries(name, text, lines)
    starts = [item.line for item in labels]
    result = []
    i = 0
    while i < len(numbers):
        first = numbers[i]
        j = i + 1
        cut = None
        while j < len(numbers):
            n, previous = numbers[j], numbers[j - 1]
            if n - previous > MAX_GAP + 1:
                break
            if n - first >= MAX_SPAN:
                if cut:
                    j = cut
                break
            boundary = bisect_right(starts, n) != bisect_right(starts, previous)
            if boundary and any(line.strip() for line in lines[first - 1:previous]):
                break
            if n - first >= 12 and (
                previous in breaks or not lines[previous - 1].strip() or n > previous + 1
            ):
                cut = j
            j += 1
        last = numbers[j - 1]
        # Avoid a one-line tail of whitespace when splitting a large block.
        if (j < len(numbers) and last - first == MAX_SPAN - 1
                and numbers[j] == last + 1 and not lines[last].strip()):
            j -= 1
            last = numbers[j - 1]
        meaningful = next((n for n in numbers[i:j] if lines[n - 1].strip()), first)
        index = bisect_right(starts, meaningful) - 1
        label = labels[index] if index >= 0 else Boundary(first, describe(lines, first, last))
        title = label.title
        # Keep the containing symbol visible when reading the next part of a
        # long function. A repeated label alone is hard to navigate by keyboard.
        if label.symbol and result and result[-1].last >= label.line:
            title += " (continued)"
        result.append(Section(first, last, title, label.symbol))
        i = j
    return result


def pack(name, data, targets, read, *, removed_by="") -> list[dict]:
    """Encode runs of equal provenance. IDs follow origins across shifts and renames."""
    result = []
    kind = category(name)
    for section in sections(name, data.text, list(targets)):
        runs = []
        digest = hashlib.blake2b(digest_size=12)
        if removed_by:
            digest.update(b"removed\0")
        for n in range(section.first, section.last + 1):
            key = targets.get(n)
            if key is None:
                continue
            sha, path, line = key
            digest.update(f"{sha}\0{path}\0{line}\0".encode())
            marked = key in read
            if runs and runs[-1][1] == n - 1 and runs[-1][2:] == [sha, marked]:
                runs[-1][1] = n
            else:
                runs.append([n, n, sha, marked])
        result.append({
            "id": digest.hexdigest(), "file": name, "kind": kind,
            "title": section.title, "symbol": section.symbol, "runs": runs,
        })
    return result


class Hunk(NamedTuple):
    old_start: int
    old_count: int
    new_start: int
    new_count: int


def hunks(diff: bytes) -> list[Hunk]:
    """Parse only Git's zero-context headers. Source lines always have a prefix."""
    header = rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@"
    return [
        Hunk(int(old), int(deleted or 1), int(new), int(added or 1))
        for old, deleted, new, added in re.findall(header, diff, re.MULTILINE)
    ]


def patch_rows(
    changes: list[Hunk], before: list[str], after: list[str],
    selected: set[int], removed: bool,
) -> list[list]:
    """Unified excerpts around only the additions/deletions under review.

    Mark omissions explicitly, especially for sections of newly added files.
    Context can extend only to the next real change.
    """
    rows = []
    for i, hunk in enumerate(changes):
        old, deleted, new, added = hunk
        start, count = (old, deleted) if removed else (new, added)
        match = [n for n in selected if start <= n < start + count]
        if not match:
            continue
        rows.append(["@", old, new, f"@@ -{old},{deleted} +{new},{added} @@", False])
        # For a zero-length range Git uses the line immediately before it.
        left = old if deleted else old + 1
        right = new if added else new + 1
        previous = changes[i - 1] if i else None
        limit = previous.new_start + max(1, previous.new_count) if previous else 1
        for offset in range(max(-3, limit - right), 0):
            rows.append([" ", left + offset, right + offset, after[right + offset - 1], False])
        for sign, lines, first, length in [
            ("-", before, old, deleted), ("+", after, new, added),
        ]:
            focus = (sign == "-") == removed
            if focus:
                lo = max(first, min(match) - 3)
                hi = min(first + length, max(match) + 4)
            else:
                lo, hi = first, min(first + length, first + 60)
            if first < lo:
                rows.append(["…", None, None, f"{lo - first} earlier lines", False])
            for n in range(lo, hi):
                rows.append([
                    sign, n if sign == "-" else None, n if sign == "+" else None,
                    lines[n - 1], focus and n in selected,
                ])
            if hi < first + length:
                rows.append(["…", None, None, f"{first + length - hi} more lines", False])
        following = changes[i + 1] if i + 1 < len(changes) else None
        end = following.new_start + (not following.new_count) if following else len(after) + 1
        for offset in range(min(3, end - right - added)):
            rows.append([
                " ", left + deleted + offset, right + added + offset,
                after[right + added + offset - 1], False,
            ])
    return rows
