"""Exercise the reviewer with a real, disposable Git history."""

import os
import sqlite3
import subprocess
import unittest
from contextlib import chdir, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

import decisions
import server
import worklist


class RepositoryTestCase(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.git("init", "-q")
        self.git("config", "user.name", "Tester")
        self.git("config", "user.email", "tester@example.org")
        self.git("config", "commit.gpgsign", "false")
        Path("src").mkdir()
        self.path = Path("src/demo #1.py")
        self.path.write_text("x = 1\ny = 2\nz = 3\n")
        self.commit("mentions [AI] in the middle")

    def git(self, *args: str):
        subprocess.run(["git", *args], check=True)

    def commit(self, subject: str):
        self.git("add", "--", str(self.path))
        self.git("commit", "-qm", subject)


class ReviewerTest(RepositoryTestCase):
    def test_schema_check_accepts_lazy_creation_and_current_tables(self):
        path = server.review_path()
        self.assertEqual(server.schema_warning(path), "")
        self.assertFalse(path.exists())
        self.assertTrue(self.add_note(server.snapshot()))
        self.assertEqual(server.schema_warning(path), "")
        server.set_read(path, [], True)
        self.assertEqual(server.schema_warning(path), "")
        self.assertNotIn('id="schema-alert"', server.page(None))

    def test_schema_check_warns_without_migrating_legacy_comments(self):
        path = server.review_path()
        with closing(sqlite3.connect(path)) as db:
            db.execute(server.SCHEMA["comments"].replace(" AUTOINCREMENT", ""))
        original = path.read_bytes()
        self.assertIn("mismatch in comments", server.schema_warning(path))
        self.assertIn('id="schema-alert"', server.page(None))
        self.assertEqual(path.read_bytes(), original)

    def test_schema_warning_survives_unreadable_marks_and_escapes_names(self):
        path = server.review_path()
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE marks (old_key TEXT)")
            db.execute('CREATE TABLE "<extra>" (id INTEGER)')
        html = server.page(None)
        self.assertIn("schema mismatch in &lt;extra&gt;, marks", html)
        self.assertNotIn("<extra>", html)

    def test_schema_check_ignores_layout_but_detects_changed_keys(self):
        path = server.review_path()
        with closing(sqlite3.connect(path)) as db:
            sql = " ".join(server.SCHEMA["marks"].lower().split())
            db.execute(sql.replace("marks", '"marks"'))
            self.assertEqual(server.schema_warning(path), "")
            db.execute("DROP TABLE marks")
            db.execute(sql.replace("primary key (sha, path, line)", "primary key (sha, line)"))
        self.assertIn("mismatch in marks", server.schema_warning(path))

    def test_only_lines_still_attributed_to_ai_are_marked(self):
        self.path.write_text("x = 1\ny = 20\nz = 30\n")
        self.commit('[AI] change "y" & <z>')
        self.path.write_text("x = 1\ny = 20\nz = 31\n")
        self.commit("review z")
        self.path.write_text("x = 1\ny = 20\nz = 31\n# local")
        rows, total, count = server.source(str(self.path))
        self.assertEqual((total, count), (4, 1))
        self.assertIn('id="L2" class="line ai"', rows)
        self.assertIn('id="L4" class="line local"', rows)
        self.assertIn("[AI] change &quot;y&quot; &amp; &lt;z&gt;", rows)
        self.assertIn('<span class="n">x</span>', rows)

    def test_commit_details_include_body_and_require_reachable_commit(self):
        base = server.git("rev-parse", "HEAD")
        message = "Subject\n\n<details> & notes\n  indented"
        self.path.write_text("new content")
        self.commit(message)
        head = server.git("rev-parse", "HEAD")
        sha = head.decode().strip()
        details = server.commit_details(head, sha)
        self.assertEqual(details["message"], message)
        self.assertEqual(details["files"], [{"status": "M", "path": str(self.path)}])
        self.assertEqual(details["parents"], base.decode().strip())
        self.assertEqual(details["author"], "Tester <tester@example.org>")
        self.assertEqual(details["committer"], details["author"])
        parents = details["parents"]
        assert isinstance(parents, str)
        self.assertEqual(server.commit_details(head, parents)["parents"], "")
        for invalid in (sha, "HEAD", "--all", ""):
            with self.assertRaises(FileNotFoundError):
                server.commit_details(base, invalid)

    def test_changed_files_follow_review_root_and_handle_renames(self):
        base = server.git("rev-parse", "HEAD").decode().strip()
        with chdir("src"):
            self.assertEqual(server.changed_files(base, ""), [
                {"status": "A", "path": self.path.name}
            ])
        renamed = "new & #1.py"
        self.git("mv", str(self.path), f"src/{renamed}")
        Path("outside").write_text("outside")
        self.git("add", "outside")
        self.git("commit", "-qm", "move source")
        with chdir("src"):
            self.assertEqual(server.changed_files("HEAD", base), [
                {"status": "R", "from": self.path.name, "path": renamed}
            ])
            self.git("rm", "-q", renamed)
            self.git("commit", "-qm", "delete source")
            self.assertEqual(server.changed_files("HEAD", "HEAD^"), [
                {"status": "D", "path": renamed}
            ])

    def test_revision_browsing_is_independent_of_the_checkout(self):
        self.path.write_text("x = 42\ny = 2\nz = 3\n")
        self.commit("[AI] update x")
        sha = server.git("rev-parse", "HEAD").decode().strip()
        self.git("mv", str(self.path), "src/renamed.py")
        self.git("commit", "-qm", "rename")
        Path("src/renamed.py").write_text("staged")
        self.git("add", "src/renamed.py")
        Path("src/renamed.py").write_text("local")
        head = server.git("rev-parse", "HEAD")
        index = server.git("ls-files", "--stage")
        with chdir("src"):
            view = server.revision_view(Path.cwd(), head, sha)
            name = self.path.name
            self.assertEqual(list(view.names), [name])
            data = server.view_source(view, name)
            assert isinstance(data, server.Blame)
            self.assertEqual(data.text, "x = 42\ny = 2\nz = 3")
            html = server.page(name, view)
            self.assertIn(f'&amp;rev={sha}', html)
            self.assertIn('id="working"', html)
            self.assertIn('class="line ai"', html)
            self.assertEqual(server.tree_counts(view)[name], (1, 3))
            key = list(data.origins[0].key)
            self.assertTrue(server.mark(name, 1, key, True, [1, 2], sha, view))
            self.assertEqual(server.tree_counts(view)[name], (0, 3))
            with self.assertRaises(FileNotFoundError):
                server.page("renamed.py", view)
            with self.assertRaises(FileNotFoundError):
                server.revision_view(Path.cwd(), head, "HEAD~1")
        self.assertEqual(server.git("rev-parse", "HEAD"), head)
        self.assertEqual(server.git("ls-files", "--stage"), index)
        self.assertEqual(Path("src/renamed.py").read_text(), "local")
        self.assertFalse(self.path.exists())

    def test_revision_preview_limits_and_directory_scope(self):
        Path("outside").write_text("outside")
        Path("src/link").symlink_to("../outside")
        Path("src/data").write_bytes(b"abc\0")
        Path("src/large").write_bytes(b"x" * (1024 * 1024 + 1))
        self.git("add", ".")
        self.git("commit", "-qm", "more files")
        head = server.git("rev-parse", "HEAD")
        with chdir("src"):
            view = server.revision_view(Path.cwd(), head, head.decode().strip())
            self.assertEqual(set(view.names), {self.path.name, "data", "large"})
            self.assertIn("Binary file", server.page("data", view))
            self.assertIn("1 MiB", server.page("large", view))

    def test_commit_counts_isolate_review_progress_in_the_active_view(self):
        name = str(self.path)
        self.path.write_text("x = 10\ny = 20\nz = 3\n")
        self.commit("[AI] update x and y")
        first = server.git("rev-parse", "HEAD").decode().strip()
        self.path.write_text("x = 10\ny = 20\nz = 30\n")
        self.commit("[AI] update z")
        second = server.git("rev-parse", "HEAD").decode().strip()
        origins = server.blame(name).origins
        self.assertTrue(server.mark(name, 1, list(origins[0].key), True))
        by_commit = {}
        self.assertEqual(server.tree_counts(by_commit=by_commit)[name], (2, 3))
        self.assertEqual(by_commit[name], {first: (1, 2), second: (1, 1)})
        self.path.write_text("x = 10\ny = 99\nz = 30\n")
        server.tree_counts(by_commit=by_commit)
        self.assertEqual(by_commit[name][first], (0, 1))
        view = server.revision_view(Path.cwd(), server.git("rev-parse", "HEAD"), first)
        server.tree_counts(view, by_commit=by_commit)
        self.assertEqual(by_commit[name], {first: (1, 2)})

    def add_note(self, state, first=1, last=1, text="Check this"):
        return server.add_comment(state, {
            "version": state.version, "file": str(self.path),
            "first": first, "last": last, "text": text,
        })

    def notes(self, state=None):
        comments = []
        server.tree_counts(state, comments=comments)
        return comments

    def missing_notes(self, state=None):
        missing = []
        server.tree_counts(state, missing=missing)
        return missing

    def test_star_disappeared_comment_without_a_live_file(self):
        view = server.snapshot()
        self.assertTrue(self.add_note(view, 1, 2))
        flag = {"id": 1, "important": True, "missing": True, "version": view.version}
        self.assertFalse(server.set_important(view, flag))
        self.path.unlink()
        state = server.snapshot()
        self.assertFalse(server.set_important(state, flag))
        flag["version"] = state.version
        self.assertTrue(server.set_important(state, flag))
        note, = self.notes()
        self.assertTrue(self.missing_notes()[0]["important"])
        self.assertEqual(note["file"], str(self.path))
        self.assertEqual(note["savedRanges"], [[1, 2]])
        self.assertEqual(note["savedRevision"], view.head.decode().strip())
        self.assertTrue(server.set_important(state, {"id": 1, "important": False}))
        self.assertFalse(self.notes())
        self.assertFalse(self.missing_notes()[0]["important"])

    def test_star_unrecoverable_local_comment_does_not_invent_a_line_number(self):
        self.path.write_text("temporary\n")
        self.assertTrue(self.add_note(server.snapshot()))
        self.path.write_text("other\n")
        state = server.snapshot()
        self.assertTrue(server.set_important(state, {
            "id": 1, "important": True, "missing": True, "version": state.version,
        }))
        note, = self.notes()
        self.assertEqual(note["savedRanges"], [])
        self.assertEqual(note["savedRevision"], "")

    def test_link_across_files_then_replace_preserves_original_evidence(self):
        self.assertTrue(self.add_note(server.snapshot(), 2, 2))
        self.path.write_text("x = 1\nreplacement\nz = 3\n")
        other = Path("README.md")
        other.write_text("new line\nanother\n")
        self.git("add", str(other))
        self.commit("rewrite y")
        state = server.snapshot()
        self.assertTrue(server.set_important(state, {
            "id": 1, "important": True, "missing": True, "version": state.version,
        }))
        original = server.comment_context(state, 1)
        link = {
            "id": 1, "file": str(self.path), "mode": "add", "first": 2, "last": 3,
            "original": "Check this", "version": state.version,
            "link_version": self.notes()[0]["link_version"],
        }
        self.assertTrue(server.link_comment(state, link))
        self.assertFalse(self.missing_notes())
        self.assertFalse(server.link_comment(state, {**link, "mode": "replace"}))
        link.update(file=str(other), first=1, last=2, link_version=self.notes()[0]["link_version"])
        self.assertTrue(server.link_comment(state, link))
        self.assertEqual(
            {n["file"]: n["ranges"] for n in self.notes()},
            {str(self.path): [[2, 3]], str(other): [[1, 2]]},
        )
        link.update(link_version=self.notes()[0]["link_version"])
        self.assertTrue(server.link_comment(state, link))  # Duplicate selections coalesce.
        self.assertTrue(server.link_comment(state, {**link, "mode": "replace", "last": 1}))
        note, = self.notes()
        self.assertTrue(note["relinked"])
        self.assertEqual(note["ranges"], [[1, 1]])
        self.assertEqual(note["file"], str(other))
        self.assertEqual(server.comment_context(state, 1, original=True), original)
        self.assertEqual(server.comment_context(state, 1)[0]["file"], str(other))
        self.assertEqual(server.schema_warning(server.review_path()), "")
        other.unlink()
        self.assertEqual(self.missing_notes()[0]["files"], [str(other)])
        self.assertEqual(self.notes()[0]["savedRanges"], [[1, 1]])
        self.assertTrue(server.delete_comment(1, "Check this"))
        with closing(sqlite3.connect(server.review_path())) as db:
            self.assertEqual(db.execute("SELECT * FROM comment_links").fetchall(), [])

    def test_link_requires_current_source_and_pending_comment(self):
        state = server.snapshot()
        self.assertTrue(self.add_note(state))
        link = {
            "id": 1, "file": str(self.path), "mode": "add", "first": 2, "last": 2,
            "original": "Check this", "version": state.version,
            "link_version": self.notes()[0]["link_version"],
        }
        self.assertTrue(server.resolve_comment(1, True))
        self.assertFalse(server.link_comment(state, link))
        self.assertTrue(server.resolve_comment(1, False))
        for invalid in ({"version": "old"}, {"original": "old"}, {"last": 99}, {"file": "../bad"},
                        {"link_version": "stale"}):
            self.assertFalse(server.link_comment(state, {**link, **invalid}))
        with closing(sqlite3.connect(server.review_path())) as db:
            self.assertFalse(decisions.exists(db, "comment_links"))
        self.path.write_text("x = 1\nother local line\n")
        self.assertFalse(server.link_comment(state, link))
        local = server.snapshot()
        self.assertTrue(server.link_comment(local, {**link, "version": local.version}))
        self.assertEqual(self.notes()[0]["ranges"], [[1, 2]])
        self.path.write_text("x = 1\ncompletely different\n")
        self.assertEqual(self.notes()[0]["ranges"], [[1, 1]])

    def change_links(self, state, note, mode, first, last, file=None):
        return server.link_comment(state, {
            "id": note["id"], "mode": mode, "first": first, "last": last,
            "file": file or str(self.path), "version": state.version,
            "link_version": note["link_version"], "original": note["text"],
        })

    def test_unstarred_links_split_and_keep_other_files_and_comments(self):
        Path("other.py").write_text("another\n")
        self.git("add", "other.py")
        self.git("commit", "-qm", "add example")
        state = server.snapshot()
        self.assertTrue(self.add_note(state, 1, 3))
        self.assertTrue(self.add_note(state, 2, 2, "Separate comment"))
        first = next(note for note in self.notes() if note["id"] == 1)
        self.assertTrue(self.change_links(state, first, "add", 1, 1, "other.py"))
        self.assertFalse(self.change_links(state, first, "unlink", 2, 2))  # stale version
        linked = next(note for note in self.notes() if note["id"] == 1)
        self.assertTrue(self.change_links(state, linked, "unlink", 2, 2))
        result = {(n["id"], n["file"]): n for n in self.notes()}
        split = result[1, str(self.path)]
        self.assertEqual(split["ranges"], [[1, 1], [3, 3]])
        self.assertEqual(result[2, str(self.path)]["ranges"], [[2, 2]])
        self.assertEqual(result[1, "other.py"]["ranges"], [[1, 1]])
        self.assertFalse(self.change_links(state, split, "unlink", 2, 2))
        self.assertTrue(self.change_links(state, split, "unlink", 1, 3))
        other, = [n for n in self.notes() if n["id"] == 1]
        self.assertFalse(other["important"])
        self.assertEqual(other["file"], "other.py")
        self.assertFalse(self.missing_notes())
        with closing(sqlite3.connect(server.review_path())) as db:
            self.assertFalse(decisions.exists(db, "important_comments"))

    def test_last_unlink_preserves_comment_for_comparison_and_reattachment(self):
        state = server.snapshot()
        self.assertTrue(self.add_note(state, 1, 2))
        original = server.comment_context(state, 1)
        self.assertTrue(self.change_links(state, self.notes()[0], "unlink", 1, 2))
        self.assertEqual(self.notes(), [])
        note, = self.missing_notes()
        self.assertTrue(note["unlinked"])
        self.assertEqual(note["files"], [str(self.path)])
        self.assertFalse(note["important"])
        self.assertEqual(server.comment_context(state, 1), original)
        self.assertFalse(self.change_links(state, note, "unlink", 1, 1))
        self.assertTrue(self.change_links(state, note, "add", 3, 3))
        self.assertEqual(self.notes()[0]["ranges"], [[3, 3]])
        self.assertFalse(self.missing_notes())
        self.assertEqual(server.comment_context(state, 1, original=True), original)
        self.assertTrue(self.change_links(state, self.notes()[0], "replace", 2, 2))
        self.assertEqual(self.notes()[0]["ranges"], [[2, 2]])

    def test_unlink_after_local_lines_are_committed_keeps_star(self):
        self.path.write_text("x = 1\nchanged\nchanged\nz = 3\n")
        state = server.snapshot()
        self.assertTrue(self.add_note(state, 2, 3))
        self.assertTrue(server.set_important(state, {
            "id": 1, "file": str(self.path), "version": state.version, "important": True,
        }))
        self.commit("save local edits")
        state = server.snapshot()
        self.assertTrue(self.change_links(state, self.notes()[0], "unlink", 2, 2))
        note, = self.notes()
        self.assertTrue(note["important"])
        self.assertEqual(note["ranges"], [[3, 3]])
        self.assertTrue(self.change_links(state, note, "unlink", 3, 3))
        saved, = self.notes()
        self.assertEqual(saved["ranges"], [])
        self.assertTrue(saved["important"])
        self.assertTrue(saved["unlinked"])
        self.assertEqual(self.missing_notes()[0]["id"], saved["id"])
        self.assertTrue(server.set_important(state, {"id": 1, "important": False}))
        self.assertTrue(self.change_links(state, self.missing_notes()[0], "add", 4, 4))
        self.assertEqual(self.notes()[0]["ranges"], [[4, 4]])

    def test_subtree_cannot_drop_links_outside_its_scope(self):
        Path("root.txt").write_text("root\n")
        self.git("add", "root.txt")
        self.git("commit", "-qm", "document")
        state = server.snapshot()
        self.assertTrue(self.add_note(state))
        self.assertTrue(server.set_important(state, {
            "id": 1, "important": True, "file": str(self.path), "version": state.version,
        }))
        link = {
            "id": 1, "file": "root.txt", "mode": "add", "first": 1, "last": 1,
            "original": "Check this", "version": state.version,
            "link_version": self.notes()[0]["link_version"],
        }
        self.assertTrue(server.link_comment(state, link))
        with chdir("src"):
            subtree = server.snapshot()
            link.update(file=self.path.name, mode="replace", version=subtree.version,
                        link_version=self.notes()[0]["link_version"])
            with self.assertRaises(decisions.Conflict):
                server.link_comment(subtree, link)
        self.assertEqual(len(self.notes()), 2)
        self.path.unlink()
        with chdir("src"):
            saved, = self.notes()
            self.assertEqual(saved["file"], self.path.name)
            self.assertEqual(saved["savedRanges"], [])
            self.assertTrue(saved["important"])
            self.assertTrue(self.missing_notes()[0]["important"])

    def test_only_fully_replaced_comments_need_verification(self):
        state = server.snapshot()
        view = server.revision_view(Path.cwd(), state.head, state.head.decode().strip())
        self.assertTrue(self.add_note(view, 1, 2))
        self.assertTrue(self.add_note(view, 1, 3))
        self.assertTrue(server.set_important(view, {
            "id": 1, "file": str(self.path), "version": view.version, "important": True,
        }))
        self.path.write_text("x = 10\ny = 20\nz = 3\n")
        self.assertEqual(len(self.missing_notes()), 1)
        self.path.write_text("x = 10\ny = 2\nz = 3\n")
        self.commit("replace x")
        first = server.git("rev-parse", "HEAD").decode().strip()
        self.assertEqual(self.missing_notes(), [])
        self.path.write_text("x = 10\ny = 20\nz = 3\n")
        self.commit("replace y")
        self.path.write_text("x = 10\ny = 200\nz = 3\n")
        state = server.snapshot()
        tip = state.head.decode().strip()
        pending, = self.missing_notes(state)
        self.assertEqual(pending["id"], 1)
        self.assertTrue(pending["important"])
        self.assertEqual(pending["files"], [str(self.path)])
        self.assertEqual(pending["originalRanges"], [[1, 2]])
        self.assertEqual(self.missing_notes(view), [])
        self.assertEqual(len(self.notes(state)), 2)  # Star remains available outside scope.
        original = server.review_path().read_bytes()
        diff = server.git("diff")
        section, = server.comment_context(state, 1)
        self.assertEqual(section["before"]["ranges"], [[1, 2]])
        self.assertEqual(section["before"]["blocks"], [[1, ["x = 1", "y = 2", "z = 3"]]])
        self.assertCountEqual(section["changes"], [first, tip])
        self.assertEqual(section["after"]["ranges"], [[1, 2]])
        self.assertEqual(section["after"]["blocks"][0][1][1], "y = 200")
        earlier, = server.comment_context(state, 1, first)
        self.assertEqual(earlier["after"]["revision"], first)
        self.assertEqual(earlier["after"]["ranges"], [[1, 1]])
        self.assertEqual(earlier["after"]["blocks"][0][1][1], "y = 2")
        self.assertEqual(server.git("diff"), diff)
        self.assertEqual(server.git("rev-parse", "HEAD"), state.head)
        self.assertEqual(server.review_path().read_bytes(), original)
        self.assertTrue(server.resolve_comment(1, True))
        self.assertTrue(self.missing_notes()[0]["resolved"])
        self.assertTrue(server.resolve_comment(1, False))
        self.assertFalse(self.missing_notes()[0]["resolved"])
        self.assertTrue(server.edit_comment(1, pending["text"], "Review again"))
        self.assertFalse(server.resolve_comment(1, True, pending["text"]))
        self.assertFalse(self.missing_notes()[0]["resolved"])
        self.assertTrue(server.resolve_comment(1, True, "Review again"))

    def test_history_handles_a_selection_from_several_commits(self):
        self.path.write_text("x = 1\ny = 20\nz = 3\n")
        self.commit("replace y")
        state = server.snapshot()
        view = server.revision_view(Path.cwd(), state.head, state.head.decode().strip())
        self.assertTrue(self.add_note(view, 1, 3))
        self.assertTrue(self.add_note(state, 1, 3))
        self.path.write_text("entirely new\n")
        state = server.snapshot()
        self.assertEqual(len(self.missing_notes(state)), 2)
        at_commit, = server.comment_context(state, 1)
        self.assertEqual(at_commit["before"]["revision"], view.version)
        self.assertEqual(at_commit["before"]["ranges"], [[1, 3]])
        self.assertEqual(at_commit["before"]["blocks"], [[1, ["x = 1", "y = 20", "z = 3"]]])
        origins = server.comment_context(state, 2)
        self.assertEqual(len(origins), 2)
        self.assertCountEqual([item["before"]["ranges"] for item in origins], [[[2, 2]], [[1, 1], [3, 3]]])

    def test_comparison_uses_reviewed_positions_and_follows_renames(self):
        self.git("mv", str(self.path), "src/renamed.py")
        self.path = Path("src/renamed.py")
        self.path.write_text("# hi\nx = 1\ny = 2\nz = 3\n")
        self.commit("rename and insert header")
        head = server.git("rev-parse", "HEAD")
        view = server.revision_view(Path.cwd(), head, head.decode().strip())
        self.assertTrue(self.add_note(view, 2, 2))
        self.git("mv", str(self.path), "src/next.py")
        self.path = Path("src/next.py")
        self.path.write_text("# hi\nx = 10\ny = 2\nz = 3\n")
        self.commit("rename and fix")
        with chdir("src"):
            state = server.snapshot()
            self.assertNotIn("originalRanges", self.missing_notes(state)[0])
            section, = server.comment_context(state, 1)
            self.assertEqual(section["before"]["file"], "renamed.py")
            self.assertEqual(section["before"]["revision"], view.version)
            self.assertEqual(section["before"]["ranges"], [[2, 2]])
            self.assertEqual(section["after"]["file"], "next.py")
            self.assertEqual(section["after"]["ranges"], [[2, 2]])
            for invalid in ("HEAD", "--all", "0" * 40):
                with self.assertRaises(FileNotFoundError):
                    server.comment_context(state, 1, invalid)
        Path("other").mkdir()
        with chdir("other"):
            self.assertEqual(self.missing_notes(), [])
            with self.assertRaises(FileNotFoundError):
                server.comment_context(server.snapshot(), 1)

    def test_deleted_file_keeps_original_excerpt_and_disappears_from_export(self):
        self.assertTrue(self.add_note(server.snapshot(), 2, 2))
        self.git("rm", "-q", str(self.path))
        self.git("commit", "-qm", "remove file")
        state = server.snapshot()
        self.assertEqual(self.notes(state), [])
        missing, = self.missing_notes(state)
        section, = server.comment_context(state, missing["id"])
        self.assertEqual(section["before"]["file"], str(self.path))
        self.assertEqual(section["before"]["ranges"], [[2, 2]])
        self.assertEqual(section["changes"], [state.head.decode().strip()])
        self.assertIn("no longer tracked", section["after"]["message"])
        self.assertNotIn("file", section["after"])
        self.assertTrue(server.delete_comment(missing["id"], missing["text"]))
        self.assertEqual(self.missing_notes(), [])
        with self.assertRaises(FileNotFoundError):
            server.comment_context(state, missing["id"])

    def test_follow_rename_before_complete_rewrite_and_staged_move(self):
        self.assertTrue(self.add_note(server.snapshot()))
        self.git("mv", str(self.path), "src/next.py")
        self.git("commit", "-qm", "rename")
        self.path = Path("src/next.py")
        self.path.write_text("rewritten\n")
        self.commit("replace everything")
        self.git("mv", str(self.path), "src/final.py")
        with chdir("src"):
            state = server.snapshot()
            section, = server.comment_context(state, 1)
            self.assertEqual(section["before"]["file"], "demo #1.py")
            self.assertEqual(section["after"]["file"], "final.py")
            self.assertEqual(section["changes"], [state.head.decode().strip()])
            then, = server.comment_context(state, 1, section["changes"][0])
            self.assertEqual(then["after"]["file"], "next.py")
            self.assertEqual(then["after"]["blocks"], [[1, ["rewritten"]]])

    def test_local_history_never_substitutes_unrelated_text(self):
        self.path.write_text("x = 1\nuncommitted\nz = 3\n")
        self.assertTrue(self.add_note(server.snapshot(), 2, 2))
        self.path.write_text("x = 1\nreplacement\nz = 3\n")
        missing, = self.missing_notes()
        section, = server.comment_context(server.snapshot(), missing["id"])
        self.assertEqual(section["file"], str(self.path))
        self.assertNotIn("before", section)
        self.assertIn("uncommitted", section["message"])
        self.assertEqual(section["after"]["file"], str(self.path))

    def test_deleted_lines_show_nearby_code_and_more_context(self):
        lines = [f"item {i}\n" for i in range(1, 51)]
        self.path.write_text("".join(lines))
        self.commit("long file")
        self.assertTrue(self.add_note(server.snapshot(), 25, 26))
        self.path.write_text("".join(lines[:24] + lines[26:]))
        state = server.snapshot()
        section, = server.comment_context(state, 1)
        self.assertEqual(section["changes"], [])
        self.assertEqual(section["before"]["blocks"][0][0], 23)
        self.assertEqual(section["before"]["ranges"], [[25, 26]])
        self.assertTrue(section["before"]["truncated"])
        self.assertEqual(section["after"]["ranges"], [])
        self.assertEqual(section["after"]["line"], 25)
        self.assertIn("nearby", section["after"]["message"])
        more, = server.comment_context(state, 1, expanded=True)
        self.assertEqual(more["before"]["blocks"][0][0], 5)
        self.assertEqual(more["before"]["ranges"], [[25, 26]])
        self.assertEqual(more["after"]["blocks"][0][1][20], "item 27")

    def test_comparison_keeps_preview_limits_and_skips_symlinks(self):
        self.assertTrue(self.add_note(server.snapshot()))
        for data, message in [(b"x\0y", "Binary"), (b"x" * (1024 * 1024 + 1), "1 MiB"), (b"", "empty")]:
            self.path.write_bytes(data)
            state = server.snapshot()
            section, = server.comment_context(state, self.missing_notes(state)[0]["id"])
            self.assertIn(message, section["after"]["message"])
            self.assertEqual(section["before"]["ranges"], [[1, 1]])
        self.path.unlink()
        self.path.symlink_to(Path(".git/config").absolute())
        section, = server.comment_context(server.snapshot(), 1)
        self.assertNotIn("file", section["after"])
        self.assertNotIn("blocks", section["after"])

    def test_history_recovers_local_text_only_if_committed_later(self):
        self.path.write_text("x = 1\nlocal\nlocal\nz = 3\n")
        self.assertTrue(self.add_note(server.snapshot(), 3, 3))
        self.path.write_text("x = 1\nnew\nlocal\nlocal\nz = 3\n")
        self.commit("save local edits")
        saved = server.git("rev-parse", "HEAD").decode().strip()
        self.path.write_text("x = 1\nnew\nlocal\nfixed\nz = 3\n")
        self.commit("replace second occurrence")
        state = server.snapshot()
        missing, = self.missing_notes(state)
        section, = server.comment_context(state, missing["id"])
        self.assertEqual(section["before"]["revision"], saved)
        self.assertEqual(section["before"]["ranges"], [[4, 4]])
        self.assertEqual(section["changes"], [state.head.decode().strip()])
        self.assertEqual(section["after"]["ranges"], [[4, 4]])
        self.assertEqual(section["after"]["blocks"][0][1][2], "fixed")

    def test_comments_follow_surviving_origins_and_historical_views(self):
        state = server.snapshot()
        revision = state.head.decode().strip()
        old = server.revision_view(Path.cwd(), state.head, revision)
        self.assertTrue(self.add_note(old, 1, 3, "Check all"))
        self.assertTrue(self.add_note(state, 2, 2))
        self.assertFalse(server.read_marks(server.review_path()))
        self.path.write_text("# header\nx = 1\ny = 42\nz = 3\n")
        self.commit("replace y")
        note, = self.notes()
        self.assertEqual(note["ranges"], [[2, 2], [4, 4]])
        self.assertEqual(note["revision"], revision)
        self.assertEqual(note["text"], "Check all")
        self.assertEqual(len(self.notes(old)), 2)
        renamed = Path("renamed.py")
        self.git("mv", str(self.path), str(renamed))
        self.git("commit", "-qm", "rename")
        self.assertEqual(self.notes()[0]["file"], str(renamed))
        with chdir("src"):
            self.assertEqual(self.notes(), [])
        renamed.write_text("entirely replaced\n")
        self.assertEqual(self.notes(), [])
        self.assertEqual(len(self.notes(old)), 2)

    def test_important_comment_uses_saved_location_only_without_survivors(self):
        state = server.snapshot()
        sha = state.head.decode().strip()
        view = server.revision_view(Path.cwd(), state.head, sha)
        self.assertTrue(self.add_note(view, 1, 2))
        self.assertTrue(self.add_note(view, 3, 3))
        number = self.notes()[0]["id"]
        flag = {"id": number, "file": str(self.path), "version": sha, "important": True}
        self.assertTrue(server.set_important(view, flag))
        self.assertEqual(server.schema_warning(server.review_path()), "")
        self.path.write_text("inserted\nx = 1\n")
        live, = self.notes()
        self.assertTrue(live["important"])
        self.assertEqual(live["ranges"], [[2, 2]])
        self.assertNotIn("savedRanges", live)
        self.path.unlink()
        saved, = self.notes()
        self.assertEqual(saved["ranges"], [])
        self.assertEqual(saved["savedRanges"], [[1, 2]])
        self.assertEqual(saved["savedRevision"], sha)
        self.assertEqual(len(self.notes(view)), 2)
        self.assertTrue(server.resolve_comment(number, True))
        self.assertTrue(self.notes()[0]["resolved"])
        self.assertTrue(server.set_important(server.snapshot(), {"id": number, "important": False}))
        self.assertEqual(self.notes(), [])
        self.assertFalse(self.notes(view)[0]["important"])

    def test_stars_respect_launch_directory_and_are_deleted_with_comments(self):
        state = server.snapshot()
        self.assertTrue(self.add_note(state))
        note, = self.notes()
        flag = {"id": note["id"], "file": str(self.path), "version": state.version, "important": True}
        self.assertFalse(server.set_important(state, {**flag, "file": "../outside"}))
        self.assertFalse(server.set_important(state, {**flag, "version": "stale"}))
        self.assertTrue(server.set_important(state, flag))
        self.path.unlink()
        with chdir("src"):
            self.assertEqual(self.notes()[0]["file"], self.path.name)
        Path("elsewhere").mkdir()
        with chdir("elsewhere"):
            self.assertEqual(self.notes(), [])
        self.assertTrue(server.delete_comment(note["id"], note["text"]))
        with closing(sqlite3.connect(server.review_path())) as db:
            self.assertEqual(db.execute("SELECT * FROM important_comments").fetchall(), [])

    def test_local_comments_do_not_attach_to_replacement_at_same_position(self):
        self.path.write_text("x = 1\nlocal\nz = 3\n")
        self.assertTrue(self.add_note(server.snapshot(), 2, 2))
        self.path.write_text("# new\nx = 1\nlocal\nz = 3\n")
        self.assertEqual(self.notes()[0]["ranges"], [[3, 3]])
        self.commit("keep local changes")
        self.assertEqual(self.notes()[0]["ranges"], [[3, 3]])
        self.path.write_text("# new\nx = 1\nother\nz = 3\n")
        self.assertEqual(self.notes(), [])

    def test_comment_resolution_and_reopening_are_independent_of_marks(self):
        self.path.write_text("ai\n")
        self.commit("[AI] change file")
        state = server.snapshot()
        self.assertTrue(self.add_note(state))
        note, = self.notes()
        self.assertFalse(note["resolved"])
        self.assertTrue(server.resolve_comment(note["id"], True))
        self.assertTrue(self.notes()[0]["resolved"])
        self.assertEqual(server.tree_counts()[str(self.path)], (1, 1))
        self.assertTrue(server.resolve_comment(note["id"], False))
        self.assertFalse(self.notes()[0]["resolved"])
        self.assertFalse(server.resolve_comment(999, True))
        self.assertRaises(ValueError, server.resolve_comment, note["id"], "false")

    def test_edit_and_delete_preserve_origins_and_reject_stale_text(self):
        state = server.snapshot()
        self.assertTrue(self.add_note(state, 1, 3))
        note, = self.notes()
        number = note["id"]
        self.assertTrue(server.resolve_comment(number, True))
        for invalid in ("  ", "x" * 8001, None):
            self.assertRaises(ValueError, server.edit_comment, number, note["text"], invalid)
        updated = "New comment\n<details>"
        self.assertTrue(server.edit_comment(number, note["text"], updated))
        self.assertFalse(server.edit_comment(number, note["text"], "stale"))
        self.assertFalse(server.delete_comment(number, note["text"]))
        self.assertEqual(self.notes(), [{**note, "resolved": True, "text": updated}])
        self.assertTrue(server.delete_comment(number, updated))
        self.assertEqual(self.notes(), [])
        self.assertFalse(server.delete_comment(number, updated))
        self.assertTrue(self.add_note(state))
        self.assertNotEqual(self.notes()[0]["id"], number)

    def test_reject_stale_or_invalid_comments(self):
        state = server.snapshot()
        for first, last in [(0, 1), (3, 2), (1, 4)]:
            self.assertFalse(self.add_note(state, first, last))
        for text in ("  ", "a" * 8001):
            with self.assertRaises(ValueError):
                self.add_note(state, text=text)
        self.assertFalse(server.add_comment(state, {
            "file": "../outside", "version": state.version,
            "first": 1, "last": 1, "text": "bad",
        }))
        self.path.write_text("changed\n")
        self.assertFalse(self.add_note(state))
        self.assertEqual(self.notes(), [])

    def test_graph_tracks_merge_parents_and_line_origins(self):
        base = server.git("rev-parse", "HEAD").decode().strip()
        self.git("branch", "side")
        self.path.write_text("x = 10\ny = 2\nz = 3\n")
        self.commit('[AI] fix "x" & <x>')
        ai = server.git("rev-parse", "HEAD").decode().strip()
        self.git("checkout", "-q", "side")
        self.path.write_text("x = 1\ny = 2\nz = 30\n")
        self.commit("update z")
        side = server.git("rev-parse", "HEAD").decode().strip()
        self.git("merge", "-q", "-m", "join", ai)
        head = server.git("rev-parse", "HEAD")
        self.assertEqual(server.commit_details(head, head.decode().strip())["files"],
                         [{"status": "M", "path": str(self.path)}])
        graph = server.commit_graph(head)
        svg = ElementTree.fromstring(graph)
        self.assertNotIn(" style=", graph)
        self.assertEqual((svg.get("width"), svg.get("height")), ("136", "60"))
        nodes = svg.findall("circle")
        self.assertEqual(len(nodes), 4)
        path = svg.find("path")
        assert path is not None
        self.assertEqual(path.attrib["d"].count("M"), 4)
        self.assertEqual(len({node.get("cy") for node in nodes}), 2)
        self.assertIn(f'id="commit-{ai}" class="ai-commit"', graph)
        self.assertIn(f'id="commit-{base}" class="other-commit"', graph)
        self.assertIn('data-message="[AI] fix &quot;x&quot; &amp; &lt;x&gt;"', graph)
        self.assertIn('data-author="Tester"', graph)
        self.assertRegex(graph, r'data-time="\d{4}-\d\d-\d\dT')
        rows = server.source(str(self.path))[0]
        for sha in (base, ai, side):
            self.assertIn(f'data-sha="{sha}"', rows)
            self.assertLessEqual(graph.index(base), graph.index(sha))
            self.assertLess(graph.index(sha), graph.index(head.decode().strip()))

    def test_tree_is_limited_to_tracked_files_below_launch_directory(self):
        Path("other").write_text("outside")
        self.git("add", "other")
        Path("src/.env").write_text("private")
        Path("src/link").symlink_to("../other")
        self.git("add", "src/link")
        with chdir("src"):
            self.assertEqual(server.files(), [self.path.name])
            self.assertIn("?file=demo+%231.py", server.page(None))
            for name in ("../other", ".env", "link", ".git/config", "/etc/passwd"):
                with self.assertRaises(FileNotFoundError):
                    server.page(name)
            Path(self.path.name).unlink()
            Path(self.path.name).symlink_to("../other")
            self.assertEqual(server.files(), [])

    def test_preserve_blank_lines_and_escape_unknown_formats(self):
        self.path = Path("src/<file>.unknown")
        self.path.write_text("\n<script>bad()</script>\n\n")
        self.commit("[AI] add data")
        rows, total, count = server.source(str(self.path))
        self.assertEqual((total, count), (3, 3))
        self.assertIn("&lt;script&gt;", rows)
        self.assertNotIn("<file>", server.page(str(self.path)))

    def test_empty_and_binary_files(self):
        self.path.write_bytes(b"")
        self.assertIn("Empty file", server.page(str(self.path)))
        self.path.write_bytes(b"\0data")
        self.assertIn("Binary file", server.page(str(self.path)))

    def test_directories_sum_lines_across_all_text_files(self):
        nested = Path("src/nested")
        nested.mkdir()
        self.path = nested / "new.py"
        self.path.write_text("hello\n")
        self.commit("[AI] create file")
        (nested / "empty").touch()
        (nested / "binary").write_bytes(b"\0data")
        self.git("add", "src")
        counts = server.tree_counts()
        self.assertEqual(counts["src/demo #1.py"], (0, 3))
        self.assertEqual(counts["src/nested/new.py"], (1, 1))
        self.assertEqual(counts["src/nested/empty"], (0, 0))
        self.assertNotIn("src/nested/binary", counts)
        self.assertEqual(counts["src/nested/"], (1, 1))
        self.assertEqual(counts["src/"], (1, 4))
        with chdir(nested):
            self.assertEqual(server.tree_counts(), {"new.py": (1, 1), "empty": (0, 0)})

    def test_cached_counts_follow_edits_and_commits(self):
        with patch.object(server, "blame", wraps=server.blame) as blame:
            self.assertEqual(server.tree_counts()["src/"], (0, 3))
            self.assertEqual(server.tree_counts()["src/"], (0, 3))
            self.assertEqual(blame.call_count, 1)
            self.path.write_text("x = 100\ny = 2\nz = 3\n# another line")
            self.assertEqual(server.tree_counts()["src/"], (0, 4))
            self.commit("[AI] update x")
            self.assertEqual(server.tree_counts()["src/"], (2, 4))
            self.path.write_text("x = 200\ny = 2\nz = 3\n# another line")
            self.assertEqual(server.tree_counts()["src/"], (1, 4))

    def test_read_overlay_reuses_blame_and_survives_restart(self):
        self.path.write_text("x = 1\ny = 20\nz = 3\n")
        self.commit("[AI] change y")
        name = str(self.path)
        with patch.object(server, "blame", wraps=server.blame) as blame:
            self.assertEqual(server.source(name)[1:], (3, 1))
            self.assertEqual(server.tree_counts()["src/"], (1, 3))
            sha = server.git("rev-parse", "HEAD").decode().strip()
            key = [sha, name, 2]
            self.assertTrue(server.mark(name, 2, key, True))
            self.assertEqual(server.tree_counts()["src/"], (0, 3))
            body, total, count = server.source(name)
            self.assertEqual((total, count), (3, 0))
            self.assertIn('id="L2" class="line read"', body)
            self.assertIn('aria-pressed="true"', body)
            self.assertEqual(blame.call_count, 1)
            server.cache.clear()
            self.assertEqual(server.tree_counts()[name], (0, 3))
            self.assertTrue(server.mark(name, 2, key, False))
            self.assertEqual(server.source(name)[1:], (3, 1))
            self.assertEqual(blame.call_count, 2)
        self.assertEqual(server.git("status", "--porcelain"), b"")

    def test_marks_follow_git_origins_and_never_cross_files(self):
        first = Path('src/é "x".py')
        second = Path("src/other.py")
        first.write_text("one\ntwo\nthree\n")
        second.write_text("one\nrest\n")
        self.git("add", "src")
        self.git("commit", "-qm", "[AI] add two files")
        sha = server.git("rev-parse", "HEAD").decode().strip()
        key = [sha, str(first), 1]
        with chdir("src"):
            self.assertTrue(server.mark(first.name, 1, key, True))
            self.assertFalse(server.mark(second.name, 1, key, True))
        renamed = Path("src/moved.py")
        self.git("mv", str(first), str(renamed))
        self.git("commit", "-qm", "move file")
        renamed.write_text("new\none\ntwo\nthree\n")
        self.assertFalse(server.mark(str(renamed), 1, key, False))
        self.assertIn('id="L2" class="line read"', server.source(str(renamed))[0])
        self.assertEqual(server.tree_counts()[str(second)], (2, 2))
        self.assertTrue(server.mark(str(renamed), 2, key, False))
        self.assertEqual(server.tree_counts()[str(renamed)], (3, 4))

    def test_selection_marks_only_ai_origins_inside_the_range(self):
        name = str(self.path)
        self.path.write_text("before\nfirst\nx = 1\n\nlocal\nlast\nafter\n")
        self.commit("[AI] insert lines")
        self.path.write_text("before\nfirst\nx = 1\n\nedit\nlast\nafter\n")
        state = server.snapshot()
        origins = server.blame(name).origins
        self.assertTrue(server.mark(name, 2, list(origins[1].key), True))
        self.assertTrue(
            server.mark(name, 4, list(origins[3].key), True, [2, 6], state.version)
        )
        self.assertEqual(
            server.read_marks(server.review_path()),
            {origins[i].key for i in (1, 3, 5)},
        )
        self.assertEqual(server.source(name)[1:], (7, 2))
        self.assertEqual(server.tree_counts()["src/"], (2, 7))

        # Keep an outside mark, and leave an already unread line in the range.
        self.assertTrue(server.mark(name, 1, list(origins[0].key), True))
        self.assertTrue(server.mark(name, 4, list(origins[3].key), False))
        self.assertTrue(
            server.mark(name, 6, list(origins[5].key), False, [2, 6], state.version)
        )
        self.assertEqual(server.read_marks(server.review_path()), {origins[0].key})
        self.assertEqual(server.source(name)[1:], (7, 4))
        self.assertEqual(server.tree_counts()["src/"], (4, 7))

    def test_selection_rejects_stale_or_unrelated_lines_as_a_unit(self):
        name = str(self.path)
        self.path.write_text("one\ntwo\nthree\n")
        self.commit("[AI] new lines")
        version = server.snapshot().version
        key = list(server.blame(name).origins[0].key)
        for selection in ([2, 3], [0, 2], [1, 4], [3, 1]):
            self.assertFalse(server.mark(name, 1, key, True, selection, version))
        # The clicked line is unchanged, but another selected line moved.
        self.path.write_text("one\nnew\ntwo\nthree\n")
        self.assertFalse(server.mark(name, 1, key, True, [1, 3], version))
        self.assertEqual(server.read_marks(server.review_path()), set())
        self.assertTrue(server.mark(name, 1, key, True))
        self.assertFalse(server.mark(name, 1, key, False, [1, 3], version))
        self.assertEqual(server.tree_counts()[name], (2, 4))

    def test_replaced_line_and_untracked_path_cannot_be_marked(self):
        self.path.write_text("ai\n")
        self.commit("[AI] new text")
        sha = server.git("rev-parse", "HEAD").decode().strip()
        key = [sha, str(self.path), 1]
        self.assertFalse(server.mark("../outside", 1, key, True))
        self.assertFalse(server.mark(str(self.path), 0, key, True))
        self.assertTrue(server.mark(str(self.path), 1, key, True))
        self.path.write_text("AI\n")
        self.assertFalse(server.mark(str(self.path), 1, key, True))
        self.commit("[AI] replace line")
        self.assertEqual(server.tree_counts()[str(self.path)], (1, 1))

    def test_watch_evicts_changed_deleted_and_replaced_files_only(self):
        other = Path("src/other")
        other.write_text("same\n")
        self.git("add", str(other))
        self.git("commit", "-qm", "add other")
        server.tree_counts()
        before = server.snapshot()
        stat = self.path.stat()
        replacement = Path("replacement")
        replacement.write_text("X = 1\ny = 2\nz = 3\n")
        os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        replacement.replace(self.path)
        self.assertNotEqual(before.version, server.snapshot().version)
        self.assertNotIn(self.path.absolute(), server.cache)
        self.assertIn(other.absolute(), server.cache)
        self.assertIn('id="L1" class="line local"', server.source(str(self.path))[0])
        other.unlink()
        server.snapshot()
        self.assertNotIn(other.absolute(), server.cache)

    def test_watch_skips_idle_ticks_and_only_checks_changed_files(self):
        other = Path("src/other")
        other.write_text("unchanged")
        self.git("add", str(other))

        def batches():
            yield set()
            yield set()
            yield {(1, str(Path("untracked").absolute()))}
            yield {(2, str(server.review_path()))}
            yield set()
            self.path.write_text("changed")
            yield {(2, str(self.path.absolute()))}

        with (
            patch.object(server, "watch", return_value=batches()),
            closing(server.updates()) as updates,
        ):
            before = next(updates)
            server.tree_counts(before)
            with (
                patch.object(server, "stamp", wraps=server.stamp) as stamp,
                patch.object(server, "git", wraps=server.git) as git,
            ):
                server.tree_counts(before)
                server.review_version()
                after = next(updates)
                stamp.assert_called_once_with(self.path)
                git.assert_not_called()
            self.assertNotEqual(before.version, after.version)
            self.assertIn(other.absolute(), server.cache)
            self.assertNotIn(self.path.absolute(), server.cache)

    def test_linked_worktree_index_and_shared_branch_events(self):
        linked = Path(self.enterContext(TemporaryDirectory())) / "linked"
        self.git("worktree", "add", "-qb", "feature/topic", str(linked))
        with chdir(linked / "src"):
            private, common = server.git_dirs(Path.cwd())

            def batches():
                yield set()
                Path("added").write_text("new")
                self.git("add", "added")
                yield {(2, str(private / "index"))}
                self.git("commit", "-qm", "[AI] new")
                yield {(2, str(common / "refs/heads/feature/topic"))}
                self.git("switch", "-q", "--detach")
                yield {(2, str(private / "HEAD"))}

            with (
                patch.object(server, "watch", return_value=batches()) as watch,
                closing(server.updates()) as updates,
            ):
                initial = next(updates)
                self.assertEqual(set(watch.call_args.args), {Path.cwd(), common})
                self.assertNotIn("added", initial.stamps)
                staged = next(updates)
                self.assertEqual(server.tree_counts(staged)["added"], (0, 1))
                committed = next(updates)
                self.assertNotEqual(staged.head, committed.head)
                self.assertEqual(server.tree_counts(committed)["added"], (1, 1))
                detached = next(updates)
                self.assertEqual(committed.head, detached.head)
                self.assertNotEqual(committed.version, detached.version)

    def test_mark_checks_the_file_before_the_watcher_delivers_changes(self):
        self.path.write_text("old\n")
        self.commit("[AI] change")
        name = str(self.path)
        state = server.snapshot()
        key = list(server.blame(name).origins[0].key)
        self.path.write_text("replacement\n")
        self.assertFalse(server.mark(name, 1, key, True, state=state))
        self.assertFalse(server.review_path().exists())


class SectionTest(unittest.TestCase):
    def test_sections_cover_every_target_exactly_once_even_with_syntax_errors(self):
        for name, line in [
            ("app.py", "def broken("), ("tests/example.spec.ts", "export function start() {"),
            ("README.md", "# My title"), ("test.txt", ""), ("theme.css", "h1 {"),
        ]:
            targets = [n for n in range(1, 301) if n % 8 and not 100 <= n < 150]
            text = "\n".join(line if n % 5 == 0 else "" for n in range(1, 301))
            with self.subTest(name=name):
                sections = worklist.sections(name, text, targets)
                actual = []
                for first, last, _, _ in sections:
                    self.assertLess(last - first, worklist.MAX_SPAN)
                    self.assertFalse(first < 100 and last >= 150)
                    actual.extend(n for n in targets if first <= n <= last)
                self.assertEqual(actual, targets)

    def test_python_section_respects_decorators_and_multiline_statements(self):
        text = (
            "class Greeter:\n    @staticmethod\n    def hello():\n"
            + "        call()\n" * 16
            + "        return (\n" + "            'Hi'\n" * 8 + "        )\n"
        )
        numbers = list(range(2, len(text.splitlines()) + 1))
        first, second = worklist.sections("example.py", text, numbers)
        self.assertEqual(first, (2, 19, "Greeter.hello", "hello"))
        self.assertEqual((second.first, second.symbol), (20, "hello"))

    def test_pack_keeps_mixed_origins_and_splits_runs_at_review_boundaries(self):
        targets = {1: ("a", "f", 3), 2: ("a", "f", 4), 4: ("b", "f", 1), 5: ("b", "f", 2)}
        data = server.Blame("a\nb\nc\nd\ne", [])
        item, = worklist.pack("a.py", data, targets, {targets[1]})
        self.assertEqual(item["runs"], [
            [1, 1, "a", True], [2, 2, "a", False], [4, 5, "b", False],
        ])
        moved = {n + 1: key for n, key in targets.items()}
        shifted, = worklist.pack("b.py", server.Blame("new\n" + data.text, []), moved, set())
        self.assertEqual(item["id"], shifted["id"])
        deleted, = worklist.pack("a.py", data, targets, set(), removed_by="a")
        self.assertNotEqual(item["id"], deleted["id"])

    def test_file_categories_include_common_test_names(self):
        for path, kind in [
            ("test/new.py", "Tests"), ("x.test.js", "Tests"), ("test_unit.py", "Tests"),
            ("app_test.go", "Tests"), ("server.py", "Source"), ("README", "Docs"),
            ("guide.md", "Docs"), ("pyproject.toml", "Config"),
        ]:
            self.assertEqual(worklist.category(path), kind)

    def test_unified_excerpts_distinguish_context_and_omissions(self):
        changes = worklist.hunks(b"@@ -2 +2 @@\n-one\n+@@ -1 +2 @@\n@@ -4,2 +3,0 @@\n")
        self.assertEqual(changes, [(2, 1, 2, 1), (4, 2, 3, 0)])
        rows = worklist.patch_rows(changes, list("abcdefg"), list("aXcfg"), {4}, True)
        self.assertEqual([r[3] for r in rows if r[0] == " "], ["c", "f", "g"])
        self.assertEqual([r for r in rows if r[-1]], [["-", 4, None, "d", True]])
        rows = worklist.patch_rows([worklist.Hunk(0, 0, 1, 120)], [], [""] * 120, {64}, False)
        self.assertEqual(sum(r[0] == "…" for r in rows), 2)
        self.assertEqual([r[2] for r in rows if r[-1]], [64])


class QueueTest(RepositoryTestCase):
    def head(self):
        return server.git("rev-parse", "HEAD").decode().strip()

    def view(self, revision=None):
        head = server.git("rev-parse", "HEAD")
        return server.revision_view(Path.cwd(), head, revision or head.decode().strip())

    def decide(self, state, ranges, **fields):
        return server.decision(state, {
            "file": str(self.path), "version": state.version, "head": state.head.decode().strip(),
            "ranges": ranges, "read": True, **fields,
        })

    def queue(self, lane="live"):
        return server.queue_data(server.snapshot(), lane)

    def test_live_review_is_pinned_to_committed_code(self):
        self.path.write_text("x = 1\ny = 42\nz = 3\n")
        self.commit("[AI] update y")
        sha = self.head()
        self.path.write_text("x = 1\ny = 99\nz = 3\n")
        self.git("add", "--", str(self.path))
        self.path.write_text("local changes\n")
        index = server.git("ls-files", "--stage")
        item, = self.queue()["items"]
        self.assertEqual(item["runs"], [[2, 2, sha, False]])
        doc = server.document_data(self.view(), str(self.path), "")
        self.assertEqual((doc["pending"], doc["total"]), (1, 3))
        self.assertIn("42", doc["html"])
        self.decide(self.view(), [[2, 2]])
        self.assertEqual(self.queue()["items"][0]["runs"], [[2, 2, sha, True]])
        self.assertEqual(self.path.read_text(), "local changes\n")
        self.assertEqual(self.head(), sha)
        self.assertEqual(server.git("ls-files", "--stage"), index)

    def test_human_replacements_retire_work_without_erasing_marks(self):
        self.path.write_text("a\nb\nc\n")
        self.commit("[AI] replace all")
        sha = self.head()
        self.decide(self.view(), [[1, 2]])
        self.path.write_text("a\nedited\nc\n")
        self.commit("manual change")
        item, = self.queue()["items"]
        self.assertEqual(item["runs"], [[1, 1, sha, True], [3, 3, sha, False]])
        self.assertEqual(len(server.read_marks(server.review_path())), 2)
        self.assertFalse(self.queue("removed")["items"])

    def test_reject_non_ai_and_invalid_ranges_before_writing_any_marks(self):
        self.path.write_text("updated\ny = 2\nupdated\n")
        self.commit("[AI] first and last")
        view = self.view()
        for invalid in [
            [], [[0, 1]], [[1, 4]], [[3, 1]], [[1, True]], [[1, 1.0]], [[1]],
            [[1, 2]], [[1, 1], [1, 1]], [[3, 3], [1, 1]], [[1, 1], [2, 2]],
        ]:
            with self.subTest(ranges=invalid), self.assertRaises(ValueError):
                self.decide(view, invalid)
        with self.assertRaises(decisions.Conflict):
            self.decide(view, [[1, 1]], version="old")
        with self.assertRaises(decisions.Conflict):
            self.decide(view, [[1, 1]], file="../demo.py")
        self.assertFalse(server.review_path().exists())
        self.decide(view, [[1, 1], [3, 3]])
        self.assertEqual(len(server.read_marks(server.review_path())), 2)

    def test_stale_blame_and_advanced_branch_are_rejected_before_watcher_runs(self):
        self.path.write_text("new\n")
        self.commit("[AI] new")
        view, working = self.view(), server.snapshot()
        self.path.write_text("changed\n")
        with self.assertRaises(decisions.Conflict):
            self.decide(working, [[1, 1]])
        self.commit("manual edit")
        with self.assertRaises(decisions.Conflict):
            self.decide(view, [[1, 1]])
        self.assertFalse(server.review_path().exists())

    def test_undo_does_not_erase_older_marks_or_comments(self):
        self.path.write_text("a\nb\nc\n")
        self.commit("[AI] add")
        view, path = self.view(), server.review_path()
        old = (self.head(), str(self.path), 1)
        server.set_read(path, [old], True)
        self.assertTrue(server.add_comment(view, {
            "file": str(self.path), "first": 1, "last": 2, "version": view.version, "text": "Keep",
        }))
        self.assertIsNone(self.queue()["activity"]["undo"])
        before = server.comment_index(path)
        action = self.decide(view, [[2, 3]])
        status = self.queue()["activity"]
        self.assertEqual((status["undo"]["id"], sum(status["days"].values())), (action, 2))
        self.assertEqual(server.schema_warning(path), "")
        with self.assertRaises(decisions.Conflict):
            decisions.undo(path, "unrelated workspace", action)
        self.assertEqual(decisions.undo(path, server.workspace_id(), action)["size"], 2)
        self.assertEqual(server.read_marks(path), {old})
        self.assertEqual(server.comment_index(path), before)
        self.assertEqual(sum(self.queue()["activity"]["days"].values()), 0)
        self.assertIsNone(self.queue()["activity"]["undo"])

    def test_conflicting_marks_rollback_the_entire_action_and_stale_undo(self):
        self.path.write_text("a\nb\nc\n")
        self.commit("[AI] add")
        view, path = self.view(), server.review_path()
        first = self.decide(view, [[2, 2]])
        with self.assertRaises(decisions.Conflict):
            self.decide(view, [[1, 3]])
        self.assertEqual(server.read_marks(path), {(self.head(), str(self.path), 2)})
        second = self.decide(view, [[2, 2]], read=False)
        self.assertFalse(server.read_marks(path))
        with self.assertRaises(decisions.Conflict):
            decisions.undo(path, server.workspace_id(), first)
        decisions.undo(path, server.workspace_id(), second)
        self.assertEqual(len(server.read_marks(path)), 1)
        decisions.undo(path, server.workspace_id(), first)
        with self.assertRaises(decisions.Conflict):
            decisions.undo(path, server.workspace_id(), second)
        self.assertFalse(server.read_marks(path))

    def test_schema_mismatch_leaves_overlay_untouched(self):
        path = server.review_path()
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE review_actions (unrelated TEXT)")
        before = path.read_bytes()
        self.assertIn("mismatch in review_actions", self.queue()["warning"])
        self.assertEqual(path.read_bytes(), before)

    def test_removals_use_the_parent_and_do_not_mark_live_origins_reviewed(self):
        name = str(self.path)
        self.path.write_text("one\ntwo\nthree\nfour\nfive\n")
        self.commit("[AI] create")
        parent = self.head()
        self.path.write_text("ONE\ntwo\nfour\nfive\n")
        self.commit("[AI] replace first and drop third")
        sha = self.head()
        item, = self.queue("removed")["items"]
        self.assertEqual((item["rev"], item["runs"]), (parent, [[3, 3, sha, False]]))
        before = self.view(parent)
        self.assertEqual(server.document_data(before, name, sha)["pending"], 1)
        with self.assertRaises(ValueError):
            self.decide(before, [[2, 3]], removal=sha)
        with self.assertRaises(FileNotFoundError):
            self.decide(self.view(), [[3, 3]], removal=sha)
        self.decide(before, [[3, 3]], removal=sha)
        self.assertEqual(decisions.read(server.review_path(), "removed"), {(sha, name, 3)})
        self.assertEqual(server.document_data(before, name, sha)["pending"], 0)
        self.assertEqual(server.document_data(before, name, "")["pending"], 5)
        self.assertEqual(server.document_data(self.view(), name, "")["pending"], 4)
        self.assertFalse(server.read_marks(server.review_path()))
        rows = server.original_changes(before, name, "3", sha)[0]["rows"]
        self.assertEqual([r for r in rows if r[-1]], [["-", 3, None, "three", True]])

    def test_file_deletion_remains_reviewable_after_path_is_reused(self):
        name, parent = str(self.path), self.head()
        self.path.unlink()
        self.commit("[AI] remove file")
        sha = self.head()
        self.path.write_text("different\n")
        self.commit("restore with new content")
        item, = self.queue("removed")["items"]
        self.assertEqual((item["rev"], item["newFile"]), (parent, ""))
        with chdir("src"):
            before = self.view(parent)
            runs = self.queue("removed")["items"][0]["runs"]
            self.assertEqual(runs, [[1, 3, sha, False]])
            delta, = server.original_changes(before, self.path.name, "2", sha)
            self.assertEqual(delta["file"], "")
            self.assertEqual([r[3] for r in delta["rows"] if r[-1]], ["y = 2"])
            self.decide(before, [[2, 2]], removal=sha, file=self.path.name)
        self.assertEqual(decisions.read(server.review_path(), "removed"), {(sha, name, 2)})
        self.assertEqual(self.queue("removed")["items"][0]["runs"][1], [2, 2, sha, True])

    def test_diff_finds_original_lines_across_renames_and_multiple_commits(self):
        self.path.write_bytes(b"X = 42\ny = 2\nz = 3\n")
        self.commit("[AI] replace x")
        sha = self.head()
        moved = Path("src/other (renamed).py")
        self.git("mv", str(self.path), str(moved))
        self.git("commit", "-qm", "rename")
        moved.write_bytes(b"X = 42\ny = 2\nZ = 5")
        self.path = moved
        self.commit("[AI] replace z")
        first, second = server.original_changes(self.view(), str(moved), "1,2,3")
        self.assertEqual(first["commit"], sha)
        self.assertEqual(first["oldFile"], "src/demo #1.py")
        self.assertEqual([r[3] for r in first["rows"] if r[0] == "-"], ["x = 1"])
        self.assertEqual([r[3] for r in first["rows"] if r[-1]], ["X = 42"])
        self.assertEqual(second["commit"], self.head())
        self.assertEqual([r[3] for r in second["rows"] if r[-1]], ["Z = 5"])
        moved.write_bytes(b"prefix\n" + moved.read_bytes())
        self.commit("insert before previous edits")
        first, second = server.original_changes(self.view(), str(moved), "2,4")
        self.assertEqual(first["locations"], {1: 2})
        self.assertEqual(second["locations"], {3: 4})

    def test_new_file_diff_escapes_source_and_preserves_line_numbers(self):
        name = "brand new.md"
        Path(name).write_bytes(b"<script>alert()</script>\r\n\r\nlast")
        self.git("add", name)
        self.git("commit", "-qm", "[AI] new file")
        view = self.view()
        doc = server.document_data(view, name, "")
        self.assertNotIn("<script>", doc["html"])
        self.assertEqual((doc["total"], doc["pending"]), (3, 3))
        patch, = server.original_changes(view, name, "2,3")
        self.assertFalse(patch["oldFile"])
        self.assertEqual([r[3] for r in patch["rows"] if r[-1]], ["", "last"])
        for lines in ("", "0", "2,-1", "4", "1," * 100 + "2"):
            with self.assertRaises(FileNotFoundError):
                server.original_changes(view, name, lines)

    def test_references_prioritize_tests_and_respect_directory_and_snapshot(self):
        phrase = "α[x].*"
        name = "test_checks #.py"
        self.path.write_text(phrase)
        Path("src", name).write_text(f"before\n{phrase}\nafter\n")
        Path("outside").write_text(phrase)
        Path("src/link").symlink_to("../outside")
        self.git("add", "--all")
        self.git("commit", "-qm", "[AI] examples")
        Path("src", name).write_text("changed")
        with chdir("src"):
            view = self.view()
            results = server.references(view, phrase, self.path.name)
            self.assertEqual(results["files"], 2)
            first, second = results["matches"]
            self.assertEqual(first["file"], name)
            self.assertEqual(first["hits"], [[2, 1, ["before", phrase, "after"]]])
            self.assertEqual(second["file"], self.path.name)
            self.assertFalse(server.references(view, "αx", "")["matches"])
            for text in ("", "x\ny", "x\0", "x" * 201):
                with self.assertRaises(FileNotFoundError):
                    server.references(view, text, "")
            with self.assertRaises(FileNotFoundError):
                server.document_data(view, "../outside", "")

    def test_live_coverage_accounts_for_binary_oversize_and_missing_previews(self):
        Path("large").write_bytes(b"X" * (server.PREVIEW_LIMIT + 1))
        Path("asset").write_bytes(b"text\0more")
        Path("sym").symlink_to("large")
        self.git("add", "--all")
        self.git("commit", "-qm", "[AI] binary data")
        queue = self.queue()
        self.assertEqual(queue["unavailable"], ["asset", "large"])
        self.assertEqual(queue["items"], [])
        with self.assertRaises(FileNotFoundError):
            self.queue("other")
        self.git("rm", "-q", "large", "asset", "sym")
        self.git("commit", "-qm", "[AI] delete unsupported assets")
        removed = self.queue("removed")
        self.assertEqual(removed["unavailable"], ["asset", "large"])
        self.assertEqual(removed["items"], [])
        self.assertFalse(server.review_path().exists())

    def test_root_commit_and_empty_queue_are_both_valid(self):
        self.assertEqual(self.queue()["items"], [])
        self.git("commit", "--amend", "-qm", "[AI] first")
        queue = self.queue()
        self.assertEqual(queue["items"][0]["runs"], [[1, 3, self.head(), False]])
        patch, = server.original_changes(self.view(), str(self.path), "1")
        self.assertEqual((patch["oldFile"], patch["parent"]), ("", ""))
        self.assertEqual(self.queue("removed")["items"], [])
        html = server.page(None, panel="review")
        self.assertIn('data-panel="review"', html)
        self.assertIn('data-parents=""', html)
        self.assertIn('id="itinerary"', html)
        self.assertNotIn(" style=", html)


if __name__ == "__main__":
    unittest.main()
