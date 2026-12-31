"""Exercise the reviewer with a real, disposable Git history."""

import os
import subprocess
import unittest
from contextlib import chdir, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import server


class ReviewerTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
