"""Local reading guides. Only the authoring CLI needs a Markdown parser."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from decisions import exists
from worklist import Hunk

if TYPE_CHECKING:
    from server import Blame

SCHEMA = {
    "review_guides": """
        CREATE TABLE IF NOT EXISTS review_guides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace TEXT NOT NULL, title TEXT NOT NULL, revision TEXT NOT NULL CHECK (revision <> ''),
            edition INTEGER NOT NULL, steps INTEGER NOT NULL,
            markdown TEXT NOT NULL, document TEXT NOT NULL
        )
    """
}


# The common Git directory already separates repositories. The workspace
# identifies the original browser bookmark, never ownership of a guide.
# Git prefixes end with '/', so a launch in src/ cannot see src-extra/.
# Root guides (including the original format) need no prefix.
IN_SCOPE = "(?1 = '' OR instr(json_extract(document, '$.prefix'), ?1) = 1)"


def catalog(path: Path, prefix: str) -> list[dict]:
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        if not exists(db, "review_guides"):
            return []
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT id, workspace, title, revision, edition, steps FROM review_guides "
            f"WHERE {IN_SCOPE} ORDER BY id DESC", (prefix,),
        )]


def get(path: Path, prefix: str, number: int) -> dict:
    if path.exists():
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            if exists(db, "review_guides"):
                row = db.execute(
                    f"SELECT * FROM review_guides WHERE {IN_SCOPE} AND id=?2", (prefix, number)
                ).fetchone()
                if row:
                    return dict(row)
    raise FileNotFoundError(f"No guide #{number} in this review directory.")


def publish(path: Path, workspace: str, title: str, revision: str, markdown: str,
            document: dict) -> int:
    fields = (title, revision, len(document["links"]), markdown, json.dumps(document, ensure_ascii=False))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(SCHEMA["review_guides"])
        row = db.execute(
            "INSERT INTO review_guides (title, revision, steps, markdown, document, workspace, edition) "
            "VALUES (?, ?, ?, ?, ?, ?, 1)", (*fields, workspace),
        )
        assert row.lastrowid is not None
        return row.lastrowid


def remove(path: Path, prefix: str, number: int, edition: int) -> bool:
    """Delete only the guide the reader confirmed, even if the library changed."""
    if any(type(n) is not int or not 0 < n < 2**63 for n in (number, edition)):
        raise ValueError
    if not path.exists():
        return False
    with closing(sqlite3.connect(path)) as db, db:
        return exists(db, "review_guides") and db.execute(
            f"DELETE FROM review_guides WHERE {IN_SCOPE} AND id=?2 AND edition=?3",
            (prefix, number, edition),
        ).rowcount == 1


def project(first: int, last: int, changes: list[Hunk]) -> tuple[int, int]:
    """Project a closed interval through a zero-context diff, including replacements.

    A pure insertion belongs to the passage only between two of its lines.
    A deletion of the entire interval leaves an empty range at the gap.
    """
    left, right = first, last
    for old, deleted, new, added in changes:
        if not deleted:
            # For zero-length sides Git gives the line *before* the gap.
            if old < first:
                left += added
            if old < last:
                right += added
        elif old + deleted <= first:
            left += added - deleted
            right += added - deleted
        elif old <= last:
            if old <= first:
                left = new if added else new + 1
            if old + deleted > last:
                right = new + added - 1 if added else new
            else:
                right += added - deleted
    return left, right


def remap(first: int, last: int, before: "Blame", after: "Blame", changes: list[Hunk]) -> dict:
    """Only preselect an intact run of the original Git line identities."""
    original = [line.key for line in before.origins[first - 1:last]]
    positions = {line.key: n for n, line in enumerate(after.origins, 1)}
    start = positions.get(original[0])
    if start and all(positions.get(key) == start + i for i, key in enumerate(original)):
        return {"focus": [start, start + len(original) - 1]}

    # Moving a block within a file can give it entirely new blame identities.
    # Offer an unambiguous verbatim match for inspection, never as review credit.
    old_text = "\n" + before.text + "\n"
    new_text = "\n" + after.text + "\n"
    passage = "\n" + "\n".join(before.text.split("\n")[first - 1:last]) + "\n"
    offset = new_text.find(passage)
    if (passage.strip() and offset >= 0 and offset == new_text.rfind(passage)
            and old_text.find(passage) == old_text.rfind(passage)):
        start = new_text.count("\n", 0, offset) + 1
        return {"candidate": [start, start + last - first], "issue": "Same text, new origin. Check before selecting."}

    left, right = project(first, last, changes)
    near = min(left, len(after.origins))
    if left > right:
        return {"near": near, "issue": "Passage removed. Showing the surrounding code."}
    # A small passage inside a large rewrite has no trustworthy boundaries.
    if right - left + 1 > max(40, 3 * len(original)) or right > len(after.origins):
        return {"near": near, "issue": "Large rewrite. Compare with the original before reviewing."}
    return {"candidate": [left, right], "issue": "Passage changed. Check before selecting."}
