# /// script
# requires-python = ">=3.12"
# dependencies = ["pygments>=2.19,<3", "watchfiles>=1.1,<2", "playwright>=1.50,<2"]
# ///
"""Optional browser regression tests. Run with uv and a local Chromium."""

import shutil
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import server
from test_server import RepositoryTestCase

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Run this script with uv for browser tests")
class BrowserTest(RepositoryTestCase):
    def setUp(self):
        super().setUp()
        self.path.write_text("def rate():\n    total = 2\n    return total\n\nz = 3\n")
        self.commit("[AI] introduce rate")
        self.path.write_text(self.path.read_text().replace("total = 2", "total = 3"))
        self.commit("[AI] change rate")
        self.change = server.git("rev-parse", "HEAD").decode().strip()
        self.path.write_text("# Manual insertion\n" + self.path.read_text())
        self.commit("move the function down")
        self.test_file = Path("src/test_rate.py")
        self.test_file.write_text("assert rate() == 3\n")
        self.git("add", str(self.test_file))
        self.git("commit", "-qm", "[AI] test the result")

        self.enterContext(patch.object(server.Handler, "log_request", lambda *_: None))
        self.site = self.enterContext(server.ReviewServer(("127.0.0.1", 0), server.Handler))
        self.site.state = server.snapshot()
        self.url = f"http://127.0.0.1:{self.site.server_port}"
        worker = Thread(target=self.site.serve_forever)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.site.shutdown)

        assert sync_playwright is not None
        playwright = self.enterContext(sync_playwright())
        executable = shutil.which("chromium") or shutil.which("google-chrome")
        browser = playwright.chromium.launch(executable_path=executable)
        self.addCleanup(browser.close)
        context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light")
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.page.set_default_timeout(8000)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(error.stack or str(error)))
        self.page.on("console", lambda m: self.errors.append(m.text) if m.type == "error" else None)
        self.key = self.page.keyboard.press
        self.find = self.page.locator
        self.page.goto(self.url)
        expect(self.find("#section-title")).to_have_text("rate")
        expect(self.find("#approve")).to_be_enabled()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_theme_is_applied_before_deferred_scripts_on_tab_switch(self):
        # Hold the first deferred script so we can inspect the initial render
        # even on machines where the entire page loads within one frame.
        held = []
        self.page.route("**/review.js", held.append)

        def switch(button, panel, scheme):
            self.find(button).click(no_wait_after=True)
            expect(self.find("body")).to_have_attribute("data-panel", panel)
            self.page.wait_for_function("document.readyState === 'interactive'")
            try:
                expect(self.find("html")).to_have_css("color-scheme", scheme)
            finally:
                held.pop().continue_()
            self.page.wait_for_load_state()
            expect(self.find("#theme")).to_have_attribute("aria-pressed", str(scheme == "dark").lower())

        self.find("#theme").click()
        switch("#browse", "files", "dark")
        switch("#show-queue", "review", "dark")
        self.page.emulate_media(color_scheme="dark")
        self.find("#theme").click()
        switch("#browse", "files", "light")
        self.page.evaluate("localStorage.removeItem('review.dark')")
        switch("#show-queue", "review", "dark")

    def test_keyboard_selection_advance_resume_undo_and_comments(self):
        self.key("Shift+ArrowDown")
        expect(self.find("#review-selection span")).to_have_text("Review 2 selected")
        self.key("r")
        expect(self.find("#batch-count")).to_have_text("2 / 5 lines")
        self.key("Escape")
        self.key("e")
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.page.reload()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.key("u")
        expect(self.find("#batch-count")).to_have_text("2 / 5 lines")
        expect(self.find(".target.read")).to_have_count(2)
        self.key("c")
        self.find("#compose textarea").fill("Check <script> and the caller")
        self.key("Control+Enter")
        expect(self.find("#inline-notes")).to_contain_text("Check <script>")
        expect(self.find("#inline-notes script")).to_have_count(0)
        self.key("Control+Shift+y")
        expect(self.find("#selected-count")).to_have_text("1 selected")
        self.find("#export").click()
        expect(self.find("#export-preview textarea")).to_have_value(
            "Working tree\n\nsrc/demo #1.py:4\nCheck <script> and the caller"
        )
        self.key("Escape")
        self.find("#comment-list").get_by_text("Resolve").click()
        expect(self.find("#export")).to_be_disabled()
        self.find("#comment-list").get_by_text("Resolved · Reopen").click()
        expect(self.find("#export")).to_be_enabled()

    def test_commit_filter_diff_link_and_temporary_detour(self):
        self.key("p")
        self.find("#filter-commit").select_option(self.change)
        expect(self.find("#plan-total")).to_have_text("1 matching line across 1 file")
        self.find("#start").click()
        expect(self.find(".target")).to_have_count(1)
        self.key("d")
        expect(self.find(".jump-line")).to_have_text("2")
        self.find(".jump-line").click()
        expect(self.find("#L3.target.cursor")).to_be_visible()
        self.key("s")
        expect(self.find("#saved-later")).to_have_text("1 section saved for later")
        self.page.reload()
        self.find("#previous-plan").click()
        expect(self.find("#L3 .mark")).to_be_disabled()
        self.key("Control+a")
        self.key("r")
        expect(self.find("#batch-count")).to_have_text("3 / 4 lines")
        self.find("#saved-later").click()
        self.find("#start").click()
        expect(self.find("#L3 .mark")).to_be_enabled()
        self.key("e")
        expect(self.find("#finish")).to_be_visible()
        self.assertEqual(len(server.read_marks(server.review_path())), 4)

    def test_verify_star_link_across_files_export_and_replace(self):
        self.assertTrue(server.add_comment(self.site.state, {
            "file": str(self.path), "first": 3, "last": 3, "version": self.site.state.version,
            "text": "Check <total> and tests",
        }))
        self.path.write_text(self.path.read_text().replace("total = 3", "total = 4"))
        self.commit("try a fix")
        self.site.state = server.snapshot()
        self.page.goto(self.url + "/?view=comments&scope=missing")
        self.find("#comment-list .compare-comment").click()
        expect(self.find(".original .highlight")).to_contain_text("total = 3")
        self.find("#comparison .star").click()
        self.find("#comparison .link-lines").click()
        expect(self.find("#link-bar")).to_contain_text("Check <total>")
        self.page.keyboard.type("demo")
        self.key("Enter")
        expect(self.find("#add-link")).to_be_disabled()
        self.find("#L3 code").click()
        self.key("Shift+ArrowDown")
        self.key("l")
        expect(self.find(".line.commented")).to_have_count(2)
        expect(self.find("#link-range")).to_contain_text("Linked")
        self.find('nav a[title="src/test_rate.py"]').click()
        expect(self.find("#link-bar")).to_be_visible()
        self.find("#L1 code").click()
        self.find("#add-link").click()
        expect(self.find("#L1.commented")).to_be_visible()
        self.find("#stop-linking").click()
        expect(self.find("#scope")).to_have_value("important")
        expect(self.find("#comment-list article")).to_have_count(1)
        expect(self.find("#comment-list a")).to_have_text(["src/demo #1.py:3-4", "src/test_rate.py:1"])
        self.find("#export").click()
        expect(self.find("#export-preview textarea")).to_have_value(
            "Working tree\n\nsrc/demo #1.py:3-4\nsrc/test_rate.py:1\nCheck <total> and tests"
        )
        self.key("Escape")
        self.find("#comment-list .link-lines").click()
        self.find("#L1 code").click()
        self.find("#replace-links").click()
        expect(self.find("#old-links")).to_contain_text("src/demo #1.py:3-4")
        self.key("Escape")
        self.find("#replace-links").click()
        self.find("#confirm-replace").click()
        expect(self.find("#replace-dialog")).to_be_hidden()
        self.find("#stop-linking").click()
        expect(self.find("#comment-list a")).to_have_text(["src/test_rate.py:1"])
        self.find("#comment-list .compare-comment").click()
        expect(self.find(".original .highlight")).to_contain_text("total = 3")
        self.find("#resolve-comparison").click()
        expect(self.find("#comparison-status")).to_have_text("Resolved")
        self.key("Escape")
        expect(self.find("#comment-list article")).to_have_count(0)
        expect(self.find("#export")).to_be_disabled()

    def test_pin_from_comparison_jump_and_link_dragged_text(self):
        self.assertTrue(server.add_comment(self.site.state, {
            "file": str(self.path), "first": 3, "last": 3, "version": self.site.state.version,
            "text": "Check the rate",
        }))
        self.path.write_text(self.path.read_text().replace("total = 3", "total = 42"))
        self.site.state = server.snapshot()
        self.page.goto(self.url + "/?view=comments&scope=missing&file=src/test_rate.py")
        self.find("#comment-list .star").click()
        expect(self.find("#comment-list .link-lines")).to_be_visible()
        self.find("#comment-list .compare-comment").click()
        self.find(".updated .pin-here").click()
        expect(self.find("#link-bar")).to_be_visible()
        expect(self.find("#L3.cursor")).to_contain_text("total = 42")
        expect(self.find("#link-range")).to_have_text("L3")
        expect(self.find(".commented")).to_have_count(0)
        start = self.find("#L2 code").bounding_box()
        end = self.find("#L4 code").bounding_box()
        assert start and end
        mouse = self.page.mouse
        mouse.move(start["x"] + 14, start["y"] + 5)
        mouse.down()
        mouse.move(end["x"] + 90, end["y"] + 5, steps=6)
        mouse.up()
        expect(self.find("#link-range")).to_have_text("L2–4")
        self.find("#add-link").click()
        expect(self.find(".line.commented")).to_have_count(3)
        self.page.reload()
        expect(self.find("#link-bar")).to_be_visible()
        self.find("#inspect-pin").click()
        self.find("#comment-list .star").click()
        expect(self.find("#link-bar")).to_be_hidden()
        self.find("#scope").select_option("all")
        expect(self.find("#comment-list a")).to_have_text("src/demo #1.py:2-4")

    def test_collect_linked_files_without_losing_the_reader_then_review_in_order(self):
        Path("README.md").write_text(
            "# Notes\n\n[Source](src/demo%20%231.py#L2)\n[Tests](./src/test_rate.py)\n"
            "[Duplicate](src/test_rate.py)\n[External](https://example.org/src/test_rate.py)\n"
            "[Escapes](../src/demo.py)\n[Untracked](notes.txt)\n"
        )
        self.git("add", "README.md")
        self.git("commit", "-qm", "write manual notes")
        self.site.state = server.snapshot()
        self.page.goto(self.url + "/?view=files")
        address = self.page.url
        self.find("#L2 code").click()
        self.key("Shift+ArrowDown")
        self.find("#review-file").click()
        expect(self.find("#queued-count")).to_have_text("1")
        expect(self.find("#L2.selected")).to_be_visible()
        expect(self.find("#L3.cursor")).to_be_visible()
        self.assertEqual(self.page.url, address)
        expect(self.find("#files")).to_be_visible()
        expect(self.find("#linked-files")).to_have_text("Linked files · 2")
        self.find("#linked-files").click()
        expect(self.find("#related-paths a")).to_have_text(["src/demo #1.py", "src/test_rate.py"])
        self.find("#queue-linked").click()
        expect(self.find("#queued-count")).to_have_text("3")
        self.assertEqual(self.page.url, address)
        self.key("/")
        self.page.keyboard.type("test_rate")
        self.key("Shift+Enter")
        expect(self.find("#queued-count")).to_have_text("3")
        expect(self.find("#files input[type=search]")).to_be_focused()
        self.key("Escape")
        self.key("q")
        expect(self.find("#session-summary")).to_contain_text("3 files · 5 unreviewed lines")
        self.find('[aria-label="Move up · src/test_rate.py"]').click()
        expect(self.find(".queued-path strong")).to_have_text(["README.md", "test_rate.py", "demo #1.py"])
        self.find("#start-session").click()
        expect(self.find("#file-step")).to_have_text("1 / 3")
        expect(self.find(".path strong")).to_have_text("README.md")
        self.key("]")
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.key("[")
        expect(self.find(".path strong")).to_have_text("README.md")
        self.find("#finish-file").click()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        expect(self.find("#file-step")).to_have_text("1 / 2")
        self.find("#clear-queue").click()
        self.key("Escape")
        expect(self.find("#queued-count")).to_have_text("2")
        self.find("#clear-queue").click()
        self.find("#save-queue").click()
        expect(self.find(".queue-empty")).to_be_visible()
        expect(self.find("#queued-count")).to_have_text("0")
        self.assertFalse(server.review_path().exists())

    def test_switch_named_and_automated_queues_and_preserve_bookmarks(self):
        self.key("j")
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.key("Control+Shift+e")
        self.find('nav a[title="src/demo #1.py"] + .queue-toggle').click()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.key("a")
        expect(self.find("#queued-count")).to_have_text("2")
        self.key("q")
        self.find("#rename-queue").click()
        self.find("#queue-name").fill("Parser")
        self.key("Enter")
        self.find("#start-session").click()
        expect(self.find(".path strong")).to_have_text("demo #1.py")
        self.find("#L4 code").click()
        self.find("#session .new-queue").click()
        self.find("#queue-name").fill("Tests")
        self.key("Enter")
        expect(self.find("#files")).to_be_visible()
        expect(self.find("#queued-count")).to_have_text("0")
        self.find("#files input[type=search]").fill("test_rate")
        self.key("Shift+Enter")
        self.find("#open-file-queue").click()
        self.find("#start-session").click()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        expect(self.find("#queued-count")).to_have_text("1")
        self.find("#session-selector").select_option("auto")
        expect(self.find("#section-title")).to_be_visible()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.find("#auto-selector").select_option(label="Parser (2)")
        expect(self.find("#L4.cursor")).to_be_visible()
        expect(self.find("#file-step")).to_have_text("1 / 2")
        self.page.reload()
        expect(self.find("#L4.cursor")).to_be_visible()
        self.find("#session-selector").select_option(label="Tests (1)")
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        expect(self.find("#file-step")).to_have_text("1 / 1")
        self.find("#delete-queue").click()
        self.find("#save-queue").click()
        expect(self.find(".queued-path strong")).to_have_text(["demo #1.py", "test_rate.py"])
        expect(self.find("#start-session")).to_contain_text("Resume")
        self.assertFalse(server.review_path().exists())

    def test_queue_changes_in_other_tab_and_missing_files_on_a_narrow_screen(self):
        self.key("Control+Shift+e")
        expect(self.find("#collect-queue option")).to_have_count(1)
        self.key("a")
        expect(self.find("#queued-count")).to_have_text("1")
        self.key("q")
        self.find("#clear-queue").click()
        other = self.page.context.new_page()
        other.goto(self.url + "/?file=src/test_rate.py")
        other.locator("#review-file").click()
        expect(self.find("#queued-count")).to_have_text("2")
        self.find("#save-queue").click()
        expect(self.find("#queue-editor [role=alert]")).to_contain_text("changed in another tab")
        self.key("Escape")
        other.locator("#files .new-queue").click()
        other.locator("#queue-name").fill("Independent queue")
        other.keyboard.press("Enter")
        expect(self.find("#session-selector option")).to_have_count(3)
        expect(self.find("#queued-count")).to_have_text("2")
        other.close()
        self.path.unlink()
        self.site.state = server.snapshot()
        self.page.set_viewport_size({"width": 375, "height": 640})
        self.page.goto(self.url + "/?view=session")
        expect(self.find("#session-summary")).to_contain_text("1 missing")
        expect(self.find(".queued-path").first).to_be_disabled()
        self.find("#start-session").click()
        expect(self.find("#file-step")).to_have_text("2 / 2")
        expect(self.find("#sidebar")).to_be_hidden()
        expect(self.find("#previous-file")).to_be_disabled()
        expect(self.find(".path strong")).to_have_text("test_rate.py")
        self.assertFalse(server.review_path().exists())

    def test_queue_from_references_and_commit_without_navigation(self):
        self.key("Control+Shift+e")
        expect(self.find("#collect-queue option")).to_have_count(1)
        address = self.page.url
        self.key("t")
        self.find("#find-form input").fill("rate")
        self.key("Enter")
        target = self.find('#search-results button[data-file="src/test_rate.py"]')
        target.click()
        expect(target).to_have_attribute("aria-pressed", "true")
        expect(self.find("#references")).to_be_visible()
        self.key("Escape")
        self.key("Control+Shift+g")
        self.find(".commit-row").filter(has_text="change rate").click()
        self.find("#changes .queue-toggle").click()
        expect(self.find("#queued-count")).to_have_text("2")
        expect(self.find("#changes")).to_be_visible()
        self.assertEqual(self.page.url, address)
        self.key("q")
        expect(self.find(".queued-path strong")).to_have_text(["test_rate.py", "demo #1.py"])
        self.find("#start-session").click()
        expect(self.find("#file-step")).to_have_text("1 / 2")
        self.key("Shift+Enter")
        expect(self.find("#file-step")).to_have_text("1 / 1")
        expect(self.find(".path strong")).to_have_text("demo #1.py")
        self.assertFalse(server.review_path().exists())

    def test_other_tab_and_new_commit_do_not_lose_the_section(self):
        self.key("f")
        self.key("Shift+ArrowDown")
        before = self.site.state.head.decode().strip()
        response = self.page.request.post(self.url + "/decision", headers={"Origin": self.url}, data={
            "file": str(self.path), "ranges": [[2, 2]], "read": True,
            "rev": before, "version": before, "head": before,
        })
        self.assertTrue(response.ok)
        expect(self.find("#L2 .mark")).to_have_attribute("aria-pressed", "true")
        expect(self.find("#L2.selected")).to_be_visible()
        expect(self.find("#L3.cursor")).to_be_visible()
        expect(self.find('[data-mode="file"]')).to_have_attribute("aria-pressed", "true")

        self.test_file.unlink()
        Path("src/new.py").write_text("a = 1\nb = 2\n")
        self.git("add", "src")
        self.git("commit", "-qm", "[AI] replace the test with a source file")
        self.site.state = server.snapshot()
        self.find("#arrivals").click()
        expect(self.find("#L3.cursor")).to_be_visible()
        expect(self.find('[data-mode="file"]')).to_have_attribute("aria-pressed", "true")
        expect(self.find("#new-lines button")).to_have_text(["Plan 2 lines", "Plan 1 line"])
        self.find("#new-lines button").last.click()
        self.find("#start").click()
        expect(self.find(".target code")).to_have_text("assert rate() == 3")
        self.key("e")
        expect(self.find("#finish")).to_be_visible()
        self.assertEqual(len(server.read_marks(server.review_path())), 1)
        self.assertFalse(self.test_file.exists())

    def test_compact_reader_search_and_paging_never_imply_review(self):
        before = self.find("#reader").bounding_box()
        self.key("z")
        expect(self.find("#sidebar")).to_be_hidden()
        after = self.find("#reader").bounding_box()
        assert before and after
        self.assertGreater(after["height"], before["height"] + 90)
        self.key("z")
        expect(self.find("#sidebar")).to_be_visible()
        self.key("t")
        expect(self.find("#search-results details").first).to_contain_text("test_rate.py")
        self.key("Escape")
        self.key("Control+Shift+e")
        self.find("#files input[type=search]").focus()
        self.page.keyboard.type("uerchz")
        expect(self.find("#files input[type=search]")).to_have_value("uerchz")
        expect(self.find("#compose")).to_be_hidden()

        long = Path("src/long.py")
        long.write_text("def hello():\n" + "    print('one two three four five six seven')\n" * 22)
        self.git("add", str(long))
        self.git("commit", "-qm", "[AI] many calls")
        self.site.state = server.snapshot()
        self.page.set_viewport_size({"width": 375, "height": 640})
        self.page.goto(self.url + "/?path=src/long.py")
        expect(self.find("#approve span")).to_have_text("Read on")
        self.key("e")
        self.page.wait_for_function("document.querySelector('#reader').scrollTop > 0")
        self.assertFalse(server.review_path().exists())
        for _ in range(8):
            if self.find("#approve span").inner_text() != "Read on":
                break
            self.key("e")
        expect(self.find("#approve span")).to_have_text("Review 23 lines")
        self.assertFalse(server.review_path().exists())


if __name__ == "__main__":
    unittest.main()
