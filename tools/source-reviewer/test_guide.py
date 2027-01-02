# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py>=4.2,<5", "pygments>=2.19,<3", "watchfiles>=1.1,<2"]
# ///
"""Exercise the authoring CLI and the guide a reader actually receives."""

import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import chdir, closing
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

import guide
import guides
import server
from test_server import RepositoryTestCase


class GuideTest(RepositoryTestCase):
    document = "# How does it add up?\n\nRead [the sum](src/demo%20%231.py#L2-L3).\n"

    def cli(self, *args, text="", ok=True):
        result = subprocess.run(
            [sys.executable, str(server.HERE / "guide.py"), *args],
            input=text, text=True, capture_output=True, timeout=20, check=False,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def displayed(self, number=1, step=1, at=""):
        html = server.guide_page(server.snapshot(), number, step, at)
        return json.loads(unescape(html.split('data-document="', 1)[1].split('"', 1)[0]))

    def head(self):
        return server.git("rev-parse", "HEAD").decode().strip()

    def test_shared_guide_survives_merge_worktree_and_branch_removal(self):
        directory = Path(self.enterContext(TemporaryDirectory())) / "publisher"
        self.git("worktree", "add", "-qb", "feature", str(directory))
        original = self.path.read_text()
        with chdir(directory):
            self.path.write_text("x = 1\ny = 20\nz = 30\n")
            self.commit("[AI] update values")
            pin = self.head()
            published = json.loads(self.cli("add", "--json", text=self.document))
            author = server.workspace_id()
            path = server.review_path()
        self.assertEqual(path, server.review_path())
        self.assertNotEqual(author, server.workspace_id())
        entry, = guides.catalog(path, server.repository_prefix())
        self.assertEqual((entry["id"], entry["workspace"], entry["revision"]), (published["id"], author, pin))
        self.assertEqual(self.displayed()["base"], pin)
        self.assertIn("outside", self.displayed()["notice"])
        self.assertEqual(self.path.read_text(), original)
        self.git("merge", "--no-ff", "-qm", "merge feature", "feature")
        self.git("worktree", "remove", str(directory))
        self.git("branch", "-d", "feature")
        self.assertFalse(directory.exists())
        self.path.write_text("# header\n" + self.path.read_text())
        self.commit("move values down after merge")
        self.assertEqual(self.displayed()["base"], pin)
        self.assertEqual(self.displayed()["focus"], [2, 3])
        self.assertEqual(self.displayed(at=self.head())["focus"], [3, 4])
        self.assertTrue(guides.remove(path, "", published["id"], 1))
        self.assertEqual(guides.catalog(path, ""), [])

    def test_squash_can_compare_head_without_mistaking_identical_text_for_same_origin(self):
        directory = Path(self.enterContext(TemporaryDirectory())) / "work"
        self.git("worktree", "add", "-qb", "feature", str(directory))
        with chdir(directory):
            self.path.write_text("x = 1\ny = 200\nz = 300\n")
            self.commit("[AI] change both values")
            pin = self.head()
            self.cli("add", text=self.document)
        self.git("merge", "--squash", "-q", "feature")
        self.git("commit", "-qm", "[AI] include the feature in one commit")
        landed = self.head()
        self.git("worktree", "remove", str(directory))
        self.git("branch", "-D", "feature")
        self.git("mv", str(self.path), "renamed.py")
        self.git("commit", "-qm", "move implementation")
        head = self.head()
        with self.assertRaises(FileNotFoundError):
            server.require_commit(server.snapshot().head, pin)
        original = self.displayed()
        self.assertEqual((original["base"], original["later"], original["focus"]), (pin, [head, landed], [2, 3]))
        # A bookmark at the squash commit still works after HEAD advances.
        saved = server.guide_passage(server.snapshot(), 1, 1, landed)
        self.assertEqual((saved["file"], saved["version"], saved["candidate"]), (str(self.path), landed, [2, 3]))
        self.assertIsNone(saved["focus"])
        result = server.guide_passage(server.snapshot(), 1, 1, head)
        self.assertEqual((result["file"], result["version"]), ("renamed.py", head))
        self.assertIsNone(result["focus"])
        self.assertEqual(result["candidate"], [2, 3])
        self.assertIn("new origin", result["issue"])
        # Removing the only pin must also remove access from this history.
        self.assertTrue(guides.remove(server.review_path(), "", 1, 1))
        with self.assertRaises(FileNotFoundError):
            server.reader_history(server.snapshot().head, pin)

    def test_guide_history_is_limited_to_visible_pins_and_their_ancestors(self):
        directory = Path(self.enterContext(TemporaryDirectory())) / "publisher"
        self.git("worktree", "add", "-q", "--detach", str(directory))
        with chdir(directory):
            self.path.write_text("x = 81\ny = 2\nz = 3\n")
            self.commit("before the guide")
            parent = self.head()
            self.path.write_text("x = 82\ny = 2\nz = 3\n")
            self.commit("pin this")
            pin = self.head()
            self.cli("add", text=self.document)
            self.path.write_text("x = 83\ny = 2\nz = 3\n")
            self.commit("after the guide")
            future = self.head()
        head = server.snapshot().head
        self.assertEqual(server.reader_history(head, pin).decode().strip(), pin)
        self.assertEqual(server.reader_history(head, parent).decode().strip(), pin)
        self.assertIn("reachable", self.cli("add", "--rev", pin, text=self.document, ok=False))
        for unlisted in (future, pin[:8], "a" * len(pin), "--all"):
            with self.assertRaises(FileNotFoundError):
                server.reader_history(head, unlisted)
        with chdir("src"):
            for hidden in (pin, parent):
                with self.assertRaises(FileNotFoundError):
                    server.reader_history(head, hidden)
        self.git("worktree", "remove", str(directory))

    def test_subdirectory_publication_rebases_links_for_a_parent_reader(self):
        directory = Path(self.enterContext(TemporaryDirectory())) / "publisher"
        self.git("worktree", "add", "-q", "--detach", str(directory))
        with chdir(directory / "src"):
            self.cli("add", text="# Subtree\n\n[Read](demo%20%231.py#L2-L3)")
        self.git("worktree", "remove", str(directory))
        path = server.review_path()
        self.assertEqual(self.displayed()["links"][0]["file"], str(self.path))
        self.assertEqual(server.guide_passage(server.snapshot(), 1, 1)["file"], str(self.path))
        with chdir("src"):
            self.assertEqual(self.displayed()["links"][0]["file"], self.path.name)
            self.assertEqual(self.displayed()["focus"], [2, 3])
        for prefix in ("sr/", "src-old/", "src/private/", "%/"):
            self.assertEqual(guides.catalog(path, prefix), [])
            with self.assertRaises(FileNotFoundError):
                guides.get(path, prefix, 1)
            self.assertFalse(guides.remove(path, prefix, 1, 1))
        self.assertTrue(guides.remove(path, "src/", 1, 1))

    def test_root_guide_from_old_worktree_is_shared_without_a_database_rewrite(self):
        title, doc = guide.compile_guide(self.document, guide.source_view("HEAD"))
        doc.pop("prefix")
        path = server.review_path()
        guides.publish(path, "deleted-worktree", title, self.head(), self.document, doc)
        before = path.read_bytes()
        self.assertEqual(self.displayed()["focus"], [2, 3])
        self.assertEqual(guides.catalog(path, "")[0]["workspace"], "deleted-worktree")
        self.assertEqual(guides.catalog(path, "src/"), [])
        self.assertEqual(path.read_bytes(), before)

    def test_cli_only_adds_new_guides_and_can_validate_without_writing(self):
        path, prefix = server.review_path(), server.repository_prefix()
        Path("walk.md").write_text(self.document)
        checked = json.loads(self.cli("add", "--dry-run", "walk.md", "--json"))
        self.assertEqual(checked["links"], [{"file": str(self.path), "first": 2, "last": 3}])
        self.assertNotIn("id", checked)
        self.assertFalse(path.exists())
        saved = json.loads(self.cli("add", "--json", "--port", "9072", "-", text=self.document))
        self.assertEqual(saved["url"], "http://127.0.0.1:9072/?view=guide&guide=1")
        self.assertEqual(server.schema_warning(path), "")
        original = guides.get(path, prefix, 1)
        self.assertEqual(original["markdown"], self.document)
        self.assertEqual(self.displayed()["focus"], [2, 3])
        for command in ("check", "list", "show", "update", "remove", "delete"):
            with self.subTest(command=command):
                error = self.cli(command, "1", text=self.document, ok=False)
                self.assertIn("invalid choice", error)
        self.cli("add", text=self.document.replace("L3", "L8"), ok=False)
        self.assertEqual(len(guides.catalog(path, prefix)), 1)
        self.cli("add", text=self.document.replace("L2-L3", "L1"))
        self.assertEqual(self.displayed(2)["focus"], [1, 1])
        self.assertEqual(guides.get(path, prefix, 1), original)
        self.assertEqual([item["id"] for item in guides.catalog(path, prefix)], [2, 1])
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'").fetchall(),
                             [("review_guides",)])

    def test_delete_requires_current_edition_and_does_not_reuse_guide_ids(self):
        path, prefix = server.review_path(), server.repository_prefix()
        self.assertFalse(guides.remove(path, prefix, 1, 1))
        self.assertFalse(path.exists())
        self.cli("add", text=self.document)
        for invalid in (True, 0, -1, 2**63):
            with self.assertRaises(ValueError):
                guides.remove(path, prefix, invalid, 1)
            with self.assertRaises(ValueError):
                guides.remove(path, prefix, 1, invalid)
        self.assertFalse(guides.remove(path, prefix, 1, 2))
        self.assertFalse(guides.remove(path, "other/", 1, 1))
        self.assertTrue(guides.remove(path, prefix, 1, 1))
        self.assertFalse(guides.remove(path, prefix, 1, 1))
        self.assertIn("no longer available", self.displayed()["problem"])
        self.cli("add", text=self.document)
        self.assertEqual([item["id"] for item in guides.catalog(path, prefix)], [2])

    def test_markdown_preserves_order_and_repeated_files_without_fake_links(self):
        markdown = """# **Inspect** `x`

A [whole file][path] and [one line](src/demo%20%231.py#L2).

- Revisit [the declaration](<src/demo %231.py#L1>).
- Ignore `[inline](fake.py)`.

```python
[example](not-real.py#L4)
```

[path]: src/demo%20%231.py
"""
        title, doc = guide.compile_guide(markdown, guide.source_view("HEAD"))
        self.assertEqual(title, "Inspect x")
        self.assertEqual([(s["file"], s["first"], s["last"]) for s in doc["links"]],
                         [(str(self.path), 0, 0), (str(self.path), 2, 2), (str(self.path), 1, 1)])
        self.assertEqual(doc["nodes"][-1]["tag"], "pre")

    def test_validation_is_atomic_and_rejects_missing_or_unsafe_targets(self):
        Path("link").symlink_to(self.path)
        Path("binary").write_bytes(b"a\0b")
        Path("large").write_bytes(b"a" * (server.PREVIEW_LIMIT + 1))
        Path("untracked").write_text("private")
        self.git("add", "link", "binary", "large")
        self.git("commit", "-qm", "Add non-previewable files")
        bad = ["untracked", "link", "binary", "large", "src/demo%20%231.py#L4", "src/demo%20%231.py#L3-L2",
               "src/demo%20%231.py#L0", "../outside", "%2e%2e/other", "/root.txt", "https://example.org"]
        text = self.document + "\n".join(f"[bad]({name})" for name in bad)
        error = self.cli("add", text=text, ok=False)
        for target in bad:
            self.assertIn(target, error)
        self.assertIn("images", self.cli("add", text=self.document + "![foo](img.png)", ok=False))
        self.assertIn("at least one", self.cli("add", text="# Title\n\nNo links", ok=False))
        self.assertIn("reachable", self.cli("add", "--rev", "unknown", text=self.document, ok=False))
        self.assertFalse(server.review_path().exists())

    def test_dirty_checkout_warns_and_excludes_staged_unstaged_and_untracked_code(self):
        sha = self.head()
        checked = json.loads(self.cli("add", "--dry-run", "--json", text=self.document))
        self.assertEqual(checked["warnings"], [])
        self.path.write_text("a\nb\nc\nd\n")
        self.git("add", "--", str(self.path))
        self.path.write_text("a\nb\nc\nd\ne\n")
        Path("new").touch()
        result = json.loads(self.cli("add", "--json", text=self.document))
        self.assertEqual(result["revision"], sha)
        self.assertIn("staged, unstaged, untracked", result["warnings"][0])
        error = self.cli("add", "--dry-run", text=self.document.replace("L3", "L4"), ok=False)
        self.assertIn("Warning: Dirty working tree", error)
        self.assertIn("only 3 lines", error)
        self.assertEqual(self.displayed()["focus"], [2, 3])
        self.assertEqual(self.path.read_text(), "a\nb\nc\nd\ne\n")
        self.assertEqual(server.git("show", ":" + str(self.path)), b"a\nb\nc\nd\n")

    def test_later_commits_follow_renames_and_insertions_without_rewriting_the_original(self):
        base = self.head()
        self.cli("add", text=self.document)
        self.path.write_text("prefix\n" + self.path.read_text() + "suffix\n")
        self.commit("shift lines")
        shifted = self.head()
        self.git("mv", str(self.path), "other.py")
        self.git("commit", "-qm", "move the code")
        renamed = self.head()
        self.path.write_text("unrelated file\n")
        self.commit("reuse the old path")
        original = self.displayed()
        self.assertEqual(original["focus"], [2, 3])
        self.assertEqual(original["base"], base)
        self.assertEqual(original["later"], [self.head(), renamed, shifted])
        self.assertEqual(self.displayed(at=shifted)["focus"], [3, 4])
        passage = server.guide_passage(server.snapshot(), 1, 1, self.head())
        self.assertEqual((passage["file"], passage["focus"], passage["issue"]), ("other.py", [3, 4], ""))
        self.assertEqual(guides.get(server.review_path(), server.repository_prefix(), 1)["markdown"], self.document)
        self.assertEqual(server.read_marks(server.review_path()), set())

    def test_rewritten_or_removed_passages_never_preselect_guessed_lines(self):
        self.cli("add", text=self.document)
        self.path.write_text("x = 1\ny = 2\nextra\nz = 3\n")
        self.commit("[AI] insert inside passage")
        inside = self.displayed(at=self.head())
        self.assertIsNone(inside["focus"])
        self.assertEqual(inside["candidate"], [2, 4])
        self.path.write_text("x = 1\na\nb\nc\n")
        self.commit("[AI] replace passage")
        changed = self.displayed(at=self.head())
        self.assertIsNone(changed["focus"])
        self.assertEqual(changed["candidate"], [2, 4])
        self.assertIn("changed", changed["issue"])
        self.path.write_text("x = 1\n")
        self.commit("remove passage")
        deleted = self.displayed(at=self.head())
        self.assertIsNone(deleted["focus"])
        self.assertIsNone(deleted["candidate"])
        self.assertEqual(deleted["near"], 1)
        self.path.unlink()
        self.commit("remove file")
        self.path.write_text("different\nunrelated\ncontent\n")
        self.commit("reuse path")
        self.assertIn("File removed", self.displayed(at=self.head())["issue"])
        self.assertEqual(self.displayed()["focus"], [2, 3])
        self.assertEqual(server.read_marks(server.review_path()), set())

    def test_only_descendants_are_valid_and_a_different_pin_creates_a_new_guide(self):
        previous = self.head()
        self.path.write_text("prefix\n" + self.path.read_text())
        self.commit("new base")
        base = self.head()
        self.cli("add", text=self.document)
        for invalid in (previous, "--all", "a" * 40):
            doc = self.displayed(at=invalid)
            self.assertEqual(doc["base"], base)
            self.assertIn("unavailable", doc["notice"])
            self.assertEqual(doc["later"], [])
        self.cli("add", "--rev", previous, text=self.document)
        self.assertEqual(self.displayed()["base"], base)
        self.assertEqual(self.displayed(2)["base"], previous)
        self.assertEqual(self.displayed(2, at=base)["focus"], [3, 4])

    def test_reverting_a_rewrite_does_not_restore_the_original_identities(self):
        self.cli("add", text=self.document)
        original = self.path.read_text()
        self.path.write_text("gone\n")
        self.commit("remove original lines")
        self.path.write_text(original)
        self.commit("[AI] reintroduce the same text")
        reverted = self.displayed(at=self.head())
        self.assertIsNone(reverted["focus"])
        self.assertEqual(reverted["candidate"], [2, 3])
        self.assertIn("new origin", reverted["issue"])
        self.path.write_text("".join(f"value = {n}\n" for n in range(80)))
        self.commit("replace entire file")
        rewrite = self.displayed(at=self.head())
        self.assertIsNone(rewrite["focus"])
        self.assertIsNone(rewrite["candidate"])
        self.assertIn("Large rewrite", rewrite["issue"])

    def test_whole_file_and_same_file_links_can_reuse_the_reader(self):
        self.cli("add", text=self.document + "\n[Step back](src/demo%20%231.py)")
        data = server.guide_passage(server.snapshot(), 1, 2, current=str(self.path))
        self.assertNotIn("html", data)
        self.assertIsNone(data["focus"])
        self.assertFalse(data["issue"])
        self.assertEqual(data["file"], str(self.path))
        self.assertEqual(data["version"], self.head())

    def test_pinned_guide_keeps_its_revision_and_rejects_cross_directory_access(self):
        sha = server.git("rev-parse", "HEAD").decode().strip()
        self.cli("add", "--rev", "HEAD", text=self.document)
        self.path.write_text("x = 0\n")
        self.commit("[AI] replace code")
        self.assertEqual(self.displayed()["focus"], [2, 3])
        html = server.guide_page(server.snapshot(), 1, 1)
        self.assertIn(f'data-revision="{sha}"', html)
        self.assertEqual(self.path.read_text(), "x = 0\n")
        self.assertIn("only 1", self.cli("add", "--rev", "HEAD", text=self.document, ok=False))
        with chdir("src"):
            self.assertEqual(guides.catalog(server.review_path(), server.repository_prefix()), [])
            self.assertIn("no longer available", self.displayed()["problem"])
            self.assertFalse(guides.remove(server.review_path(), server.repository_prefix(), 1, 1))
            self.cli("add", text="# Local guide\n[Read](demo%20%231.py#L1)")
            self.assertEqual(self.displayed(2)["focus"], [1, 1])
        self.assertEqual(guides.get(server.review_path(), server.repository_prefix(), 1)["markdown"], self.document)

    def test_mismatched_schema_prevents_publication(self):
        path = server.review_path()
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE wrong(id)")
        original = path.read_bytes()
        self.assertIn("schema mismatch", self.cli("add", text=self.document, ok=False))
        self.assertIn("database", self.displayed()["problem"])
        self.assertEqual(original, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
