"""Atomic review actions and exact undo for the shared, local SQLite overlay."""

import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
from time import time

type Key = tuple[str, str, int]
TABLES = {"live": "marks", "removed": "removal_marks"}
SCHEMA = {
    table: f"""
        CREATE TABLE IF NOT EXISTS {table} (
            sha TEXT, path TEXT, line INTEGER,
            PRIMARY KEY (sha, path, line)
        ) WITHOUT ROWID
    """ for table in TABLES.values()
}
SCHEMA["review_actions"] = """
    CREATE TABLE IF NOT EXISTS review_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace TEXT NOT NULL, created INTEGER NOT NULL,
        lane TEXT NOT NULL, file TEXT NOT NULL, revision TEXT NOT NULL,
        line INTEGER NOT NULL, reviewed INTEGER NOT NULL,
        size INTEGER NOT NULL, origins TEXT NOT NULL
    )
"""


class Conflict(Exception):
    """The file or the review overlay changed after the page was rendered."""


def exists(db, table):
    return db.execute("SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = ?", (table,)).fetchone()


def read(path: Path, lane: str = "live") -> set[Key]:
    if not path.exists():
        return set()
    table = TABLES[lane]
    with closing(sqlite3.connect(path)) as db:
        if not exists(db, table):
            return set()
        return set(db.execute(f"SELECT sha, path, line FROM {table}"))


def compact(keys: list[Key]) -> str:
    """A large selection normally takes only one entry per contiguous origin."""
    runs = []
    for (sha, path), group in groupby(sorted(keys), key=lambda key: key[:2]):
        last = -1
        for _, _, line in group:
            if line == last + 1:
                runs[-1][-1] = line
            else:
                runs.append([sha, path, line, line])
            last = line
    return json.dumps(runs, separators=(",", ":"))


def update(db, lane: str, keys: list[Key], reviewed: bool) -> None:
    table = TABLES[lane]
    sql = (f"INSERT OR IGNORE INTO {table} VALUES (?, ?, ?)" if reviewed
           else f"DELETE FROM {table} WHERE sha=? AND path=? AND line=?")
    if db.executemany(sql, keys).rowcount != len(keys):
        raise Conflict("These lines were changed in another tab. Refresh before reviewing again.")


def record(
    path: Path, workspace: str, lane: str, file: str, revision: str, line: int,
    keys: list[Key], reviewed: bool,
) -> int:
    if not keys or type(reviewed) is not bool or lane not in TABLES:
        raise ValueError
    keys = list(dict.fromkeys(keys))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(SCHEMA[TABLES[lane]])
        db.execute(SCHEMA["review_actions"])
        update(db, lane, keys, reviewed)
        cursor = db.execute(
            "INSERT INTO review_actions "
            "(workspace, created, lane, file, revision, line, reviewed, size, origins) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (workspace, int(time()), lane, file, revision, line, reviewed, len(keys), compact(keys)),
        )
        assert cursor.lastrowid is not None
        return cursor.lastrowid


def undo(path: Path, workspace: str, number: int) -> dict:
    """Undo only the last action across worktrees to avoid overwriting newer decisions."""
    if type(number) is not int or not 0 < number < 2**63:
        raise ValueError
    stale = Conflict("A newer review was saved. Refresh before undoing.")
    if not path.exists():
        raise stale
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        if not exists(db, "review_actions"):
            raise stale
        last = db.execute("SELECT * FROM review_actions ORDER BY id DESC LIMIT 1").fetchone()
        if not last or last["id"] != number or last["workspace"] != workspace:
            raise stale
        keys = [
            (sha, name, line)
            for sha, name, start, end in json.loads(last["origins"])
            for line in range(start, end + 1)
        ]
        update(db, last["lane"], keys, not last["reviewed"])
        db.execute("DELETE FROM review_actions WHERE id = ?", (number,))
        return {key: last[key] for key in ("lane", "file", "revision", "line", "size", "reviewed")}


def activity(path: Path, workspace: str) -> dict:
    """Local calendar days. Undo removes an action from the totals."""
    days = {(date.today() - timedelta(days=i)).isoformat(): 0 for i in reversed(range(7))}
    result = {"days": days, "undo": None}
    if not path.exists():
        return result
    with closing(sqlite3.connect(path)) as db:
        if not exists(db, "review_actions"):
            return result
        db.row_factory = sqlite3.Row
        last = db.execute(
            "SELECT id, workspace, lane, file, revision, line, reviewed, size "
            "FROM review_actions ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if last and last["workspace"] == workspace:
            result["undo"] = dict(last)
        for day, count in db.execute(
            "SELECT date(created, 'unixepoch', 'localtime') AS day, sum(size) "
            "FROM review_actions WHERE workspace = ? AND reviewed = 1 "
            "AND created >= unixepoch('now', '-8 days') GROUP BY day", (workspace,)
        ):
            if day in days:
                days[day] = count
    return result
