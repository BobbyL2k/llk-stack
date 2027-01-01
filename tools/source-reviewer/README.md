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

- Use the folder button or **Ctrl+Shift+E** to toggle the file browser.
  Use the branch button or **Ctrl+Shift+G** for Git. Each shortcut opens
  its view or collapses the sidebar if that view is already open.
  Drag the right edge or focus the divider and press the left or right arrow key to resize it.
- Use **#** to hide or show commit hashes. Review buttons and **Local** stay
  visible. The browser remembers the width, desktop sidebar visibility and
  hash setting. On small screens the file browser starts closed.
- Toggle **History** with **Ctrl+Shift+M** or its heading. The browser remembers
  this setting. The graph shows commits reachable from HEAD across the repository,
  oldest on the left, with parents before children. Amber means `[AI]`, slate
  means other commits. Blue rings identify the commits behind the cursor,
  selected lines or dragged text. Local edits have no commit.
  Hover a node or Tab into the graph and use **←** and **→** to see the
  subject, author, short hash and local commit time. Click a node or press
  **Enter** or **Space** on it to open Git with the full message, author,
  committer, timestamps, hash and parents. Git starts at HEAD and remembers
  the last inspected commit in the tab.
- Click the short or full commit hash in Git to browse that revision. The
  header shows the revision and a **Working tree** link to return to local
  files. Switching views keeps the current path if available, otherwise
  opens README.md or the first file. The revision is part of the URL, so
  different tabs can browse different snapshots. Selecting another graph
  node only changes the details until you click its hash.
- **Changed files** lists changes under the launch directory, comparing merges
  with their first parent. Click a path to open it in the active view.
  **Lines** and **File %** share the file explorer setting and cover the whole
  file. **Commit %** shows the share of AI lines attributed to the selected
  commit in that file that remain unreviewed. For example, reviewing 3 of
  its 4 lines leaves 25%. A dash means no applicable lines or no preview.
  To include lines replaced by later edits, browse the commit itself.
- Press `/` to search file paths and Enter to open the first match.
- **Unreviewed only** keeps files with at least one amber line and hides
  folders with no matching files. It works alongside file search.
- **Lines / %** switches between unreviewed line counts and their share of
  total lines. Folder percentages use all previewable lines below the folder,
  including files hidden by the filter. Hover a number for the exact totals.
  Both settings persist in the browser.
- Amber lines come from commits whose subjects start with `[AI]`.
  Drag across the code, then click **AI** within the selection to mark
  its AI lines read or **✓** to mark them unread. Partial lines and blank
  lines between the endpoints count. Local edits and other commits stay unchanged.
  Clicking either tag outside the selection affects only that line.
  The arrows jump between contiguous unread sections.
- Click a line to place the cursor, or use **↑** and **↓** to move from
  the first line or a linked line. Hold **Shift** while moving to extend or
  shrink a selection. A plain arrow key returns to a single line.
- Press **R** to toggle review on the cursor line or selection. If any AI
  lines in the selection are unread, **R** marks them read. Otherwise it
  marks them unread. Dragged text takes priority. Before placing the cursor
  or after pressing **Esc**, **R** works on the line under the pointer.
- Blue **Local** lines are uncommitted. Hover a hash to see the subject
  and original location. Click a line number for a link.

## Comments

- Click a line, drag across code, use **Shift+↑/↓**, or press **Ctrl+A** for
  the entire file. Press **C** or click the comment button beside **#**.
  If the selection overlaps comments, use **↑/↓** and **Enter** to edit one
  or **A** to add another. Save with **Ctrl+Enter** or cancel with **Esc**.
  A purple mark identifies lines with pending comments.
- **Ctrl+Shift+Y** or the speech bubble beside Git toggles the comments
  sidebar. The shortcut focuses the first **Edit** or **Compare** button when available.
  Use **Edit** to change the text without moving the comment or changing
  its status. **Delete** asks for confirmation and removes the comment
  from every revision. Choose **All surviving comments** under the launch
  directory or **Current file**.
  In a historical view, **Written at this commit** limits the list to
  comments created while browsing that revision. A location links to the
  first surviving line.
- Click **☆** to mark a comment important. **Show important outside scope**
  is on by default and remembers your preference. It adds a separate group for
  starred comments outside the selected scope, including those whose lines are
  gone. In-scope comments always appear normally. If no lines survive, the
  saved path and line numbers are labeled as they were when starred.
- Pending comments in scope start selected. Outside comments start unchecked.
  Selecting **All** includes visible pending comments from both groups.
  **None** clears the selection. **Resolve** excludes a
  comment from export and **Reopen** makes it pending again.
- **Export** opens a preview with repository-relative paths, line numbers
  and the selected comments. **Copy** puts it on the clipboard. Historical
  exports identify the commit because line numbers can differ locally.

### Verify comments after a change

In the working tree, open **Comments** with **Ctrl+Shift+Y** and click
**N to verify** or choose **No surviving lines**. This lists comments under
the launch directory that have lost every matching line, including starred
comments. Pending comments come first. A partial match stays in the usual
list with its surviving lines. The verification list is separate from export.

1. Click **Compare**. Purple highlights the original lines. Green highlights
   the nearby changed block in the working tree. If the lines were simply
   removed, the reviewer shows surrounding code or indicates that the file
   is gone. **More context** expands each excerpt from 2 to 20 lines on
   each side. Click a file path to open the full file at that line in a new tab.
2. When Git identifies commits that changed the lines, select one to see
   the file immediately after that commit. Select **Working tree** to see
   the current version again. These changes are clues for checking a fix.
   No files are checked out and no comments are resolved automatically.
3. Choose **Resolve** if the change addresses the comment. **Reopen**
   returns it to pending. Use **←** and **→** for the previous and next
   comments, and **Esc** to close. Resolved items remain accessible under
   **No surviving lines** even when the pending count reaches zero.

Comments follow Git blame origins across edits and renames. The reviewer
loads the original file from the recorded revision when possible. For
working-tree comments it uses the commits that introduced the lines, so
one comment can have excerpts from several versions. History is limited to
commits reachable from HEAD and files under the launch directory.

Uncommitted lines use a text fingerprint, file path and occurrence number
in the same worktree. The reviewer looks for matching text in later commits.
Matching repeated lines is approximate, especially after a rename or reorder.
If the text disappeared without ever being committed, the reviewer can show
the comment and file path but cannot reconstruct that text.

## Read marks

The reviewer keeps a local overlay in `source-reviewer.sqlite3` inside
Git's common directory. The first mark or comment creates the file. Linked
worktrees and subdirectory launches share it. Separate clones have their
own marks. To see the file location, run
`git rev-parse --path-format=absolute --git-common-dir` and append
`/source-reviewer.sqlite3`.

Each mark records the full commit SHA, original repository-relative path
and original line number from Git blame. The path distinguishes lines in
different files changed by the same commit. A mark follows a line through
insertions and renames when Git preserves its origin. A rewritten commit
with a new SHA gets a fresh review. The overlay stores comment text and line identities, without copying the source.

## Database schema checks

On startup and when loading a file, the reviewer checks existing table
definitions against `SCHEMA` in `server.py`. A missing database or a table
that has not yet been used is normal. A mismatch produces a terminal warning
at startup and a banner in the reviewer. The check opens SQLite read-only.

The reviewer does not migrate existing tables. If warned, back up the database
and use the current definitions for a one-off migration. Verify the existing
records and reload the page to confirm that the warning has cleared.

## Refresh and caching

Historical views use `git ls-tree` and revision-specific `git blame` to read
commits reachable from HEAD under the launch directory. They leave the
working tree, index and HEAD untouched. Review marks share the same database
and line origins across historical and working views.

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
