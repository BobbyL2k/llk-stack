# Source Reviewer

To review the whole repository, start in its root directory.

```sh
uv run tools/source-reviewer/server.py
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Use `--port 9000` to change
the port. Stop with Ctrl+C. To browse just a subtree, launch the same
script from that directory.

```sh
cd packages/llm-client
uv run ../../tools/source-reviewer/server.py
```

- Press `/` to search file paths and Enter to open the first match.
- **Unreviewed only** keeps files with at least one amber line and hides
  folders with no matching files. It works alongside file search.
- **Lines / %** switches between unreviewed line counts and their share of
  total lines. Folder percentages use all previewable lines below the folder,
  including files hidden by the filter. Hover a number for the exact totals.
  Both settings persist in the browser.
- Amber lines come from commits whose subjects start with `[AI]`.
  Drag across the code, then click **[AI]** within the selection to mark
  its AI lines read or **✓** to mark them unread. Partial lines and blank
  lines between the endpoints count. Local edits and other commits stay unchanged.
  Clicking either tag outside the selection affects only that line.
  The arrows jump between contiguous unread sections.
- Blue **Local** lines are uncommitted. Hover a hash to see the subject
  and original location. Click a line number for a link.

## Read marks

The reviewer keeps a local overlay in `source-reviewer.sqlite3` inside
Git's common directory. It creates the file on the first mark. Linked
worktrees and subdirectory launches share it. Separate clones have their
own marks. To see the file location, run
`git rev-parse --path-format=absolute --git-common-dir` and append
`/source-reviewer.sqlite3`.

Each mark records the full commit SHA, original repository-relative path
and original line number from Git blame. The path distinguishes lines in
different files changed by the same commit. A mark follows a line through
insertions and renames when Git preserves its origin. A rewritten commit
with a new SHA gets a fresh review. No source text is stored in the overlay.

## Refresh and caching

The server builds the tracked file list at startup. `watchfiles` listens for
filesystem events in the launch directory and Git metadata directories.
An ordinary save, replacement or deletion updates only the affected paths.
Index changes refresh the tracked file list. HEAD and branch changes update
the repository snapshot, including in linked worktrees.

The file view and tree share parsed blame in memory. An edit evicts the
affected entry. A new HEAD invalidates the old history. Review clicks check
the selected file again before saving. Marks update counts without invalidating
blame.

Visible tabs check `/version` every 1.5 seconds. This reads the in-memory
version and the review database timestamp without walking the checkout.

The server binds only to IPv4 loopback, has no authentication and provides
read-only access to Git-tracked files under the launch directory. Other
users on the same machine may be able to reach it. Symlinks, submodules,
conflicted entries, binary files and files over 1 MiB have no preview.
The tree shows `…` during the first scan and `—` where a count is unavailable.
uv installs Pygments and watchfiles from the script metadata. No frontend
build is needed.

Run the tests from the repository root with
`uv run --with pygments --with watchfiles tools/source-reviewer/test_server.py`.
