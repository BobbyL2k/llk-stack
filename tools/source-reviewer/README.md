# Source Reviewer

Review AI-authored code after it lands. Follow a reading guide, collect
whole files as you explore, or let the reviewer plan a batch of changes.
All three share review marks and comments. Reviewing a line means you have read it.
You can still have an open question about it.

From the repository root, run

```sh
uv run tools/source-reviewer/server.py
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Use `--port 9000` for another
port. Stop with Ctrl+C. The directory you start in sets the review scope.
For example, to review only one package, run

```sh
cd packages/llm-client
uv run ../../tools/source-reviewer/server.py
```

The server needs Python 3.12 or newer. uv provides Pygments and watchfiles.
There is no frontend build. Restart the server after changing the reviewer
itself so it serves the new templates and scripts.

## Follow a reading guide

Ask an agent to use the [source-reviewer-guide skill](../../.agents/skills/source-reviewer-guide/SKILL.md)
to walk you through a question. For example, “How does a streaming response
reach the caller? Make me a Source Reviewer guide that includes the tests
and shows where cancellation can happen.”

Open the link the agent returns or choose **Queue → Reading guides**. The
guide stays beside the full source file. Click any numbered link or use
**[** and **]** to follow the explanation in order. The footer shows your
position in the document and the number of unreviewed AI lines in the
passage. Click the path or press **G** to select that passage again. **R**
reviews or reopens the selection, **C** comments on it, and **U** undoes a review.
Reading, switching passages and reaching the end never mark lines for you.
Explore **Files**, then press **Q** to return. The library remembers your
passage, reading position and chosen commit in this browser. Use the same
host and port to keep that bookmark when you change worktrees.

Linked worktrees share one guide library. Publish in a feature worktree,
merge it, remove the worktree and open the same guide in your main checkout.
The guide ID stays the same. Starting the server at the repository root
shows every guide. Starting it in a package shows only guides published
in that package or its subdirectories.

To delete a guide, click the trash icon beside its card in **Reading guides**
or beside the queue picker while reading it. Check the title, guide number
and pinned commit, then choose **Delete guide**. Deletion is permanent
across all linked worktrees. It leaves other guides, source files, marks
and comments in place.

### Read the same guide after the code changes

New guides open at the commit used for publication. Use **Read at** to
choose HEAD or an intermediate commit on the path from that commit to HEAD.
The reviewer switches snapshots without touching your checkout. The prose
still describes the original code. Use **Original** to compare the same step.

- A passage that retains its Git origins stays selected at its new line
  numbers. The reviewer also follows file renames that Git can identify.
- Amber lines show a possible replacement. Check them before clicking
  **Select** in the footer or pressing **G**. You can also select the right
  lines yourself. Replacement lines have their own review status.
- If a passage disappeared or a rewrite is too broad, the reader shows
  nearby code where possible. If the file disappeared, continue to the
  next link or view the original.

A normal merge or fast-forward keeps the original commit in history.
Before a merge, or after a squash or rebase, the original may be outside
your current branch. In that case **Read at** offers the original, this
worktree's HEAD and commits on the current side of the fork. You can keep
reading at a squash commit even as new changes land.

The guide records a SHA in SQLite without creating a Git ref. If Git
eventually prunes an unreferenced commit, you can still read the guide.
The reviewer warns you and opens matching paths at HEAD. You'll need to
select lines yourself because it can no longer verify the original ranges.

### Publish a guide

Run `guide.py` from the worktree containing the code you want to explain.
It works even when the server is stopped. Try the included
[Undo walkthrough](examples/undo.md) from the repository root.

```sh
uv run tools/source-reviewer/guide.py add tools/source-reviewer/examples/undo.md --dry-run
uv run tools/source-reviewer/guide.py add tools/source-reviewer/examples/undo.md
```

Write one UTF-8 Markdown document with a `#` title or supply `--title`.
Links use paths relative to the directory where you run the CLI. The reader
adjusts those paths when you open a package guide from the repository root.
Each link becomes one step, including repeated visits to a file. Ranges
are one-based and inclusive.

```markdown
# What can Undo restore?

Read [the guard](tools/source-reviewer/decisions.py#L106-L108).
Why check the workspace as well as the action ID? Follow
[the inverse update](tools/source-reviewer/decisions.py#L114) to see
which marks it changes.
```

A link without a range opens a whole file without selecting lines. Encode
spaces as `%20` and a literal `#` as `%23`. Use local, previewable files.
The CLI parses CommonMark with markdown-it-py. Code spans and fences keep
literal examples. Raw HTML is displayed as text. Images and external links
are unsupported. Limits are 256 KiB and 512 links per guide.

The agent CLI only supports **add**. It validates every link before saving a
new guide and printing its ID and local URL. Revisions of the same walkthrough
get separate IDs, even if they share a title. Keep the source Markdown if you
plan to revise the document.

- Use `add --dry-run` to validate a draft and see the passage order without
  writing to the database.
- The pin defaults to the full SHA of HEAD. Choose a reachable commit with
  `--rev <sha>`. Dirty files trigger a warning. Local edits never enter the
  snapshot. Check line numbers with `git show HEAD:path/from/repository/root | nl -ba`.
- Use `-` for stdin, `--json` for structured output and `--port` for URLs
  pointing to a custom server port.

## Build a file queue

Use **Files** for a two-pass review. First follow the structure of the
repository and collect paths. Then read the files in the order you chose.

1. In **Files**, use the **Add to** menu to choose a list or **+ New** to
   name one. A **Reading list** is ready for the first file. Create separate
   queues for different tasks. A file can belong to several queues.
2. Press **A** or click **Queue file** to add the current file. The reader
   stays in place. Press **A** again to remove it. Use **+** beside a path
   to queue an unopened file. The same control is available in a commit’s
   changed files and **T** reference results while browsing. Search with
   **/** and press **Shift+Enter** to add the first match and select the
   query for your next search.
3. When reading a README, try **Linked files**. It lists recognized Markdown
   links, reference definitions and inline code paths that match tracked
   files in this tree. You can queue them individually or all at once.
   Duplicate paths are skipped. External links are never fetched.
4. **View queue** opens the list beside the current file. The queue count
   includes files with no unreviewed AI lines. Use the arrows to reorder
   files, **×** to remove one, or **Clear queue** to empty just this list.
   Clearing or deleting a queue requires confirmation.
5. Choose **Start review** or click a queued path. The reader opens the full
   working file, including local edits. Use **[** and **]** to move between
   files. Missing paths remain visible and are skipped. Choose **Done & next**
   or press **Shift+Enter** in the reader to remove the current file and open
   the next available one. Only explicit review actions such as **R** change
   line marks.

Use the menu at the top of **Queue** to switch between a named list and
**Automated · HEAD**. Each file queue remembers its last file, line cursor
and scroll position. **Resume** returns there after a detour. If the file
has changed, double-check the restored line number. Browsing a historical
snapshot uses its own file queues for that revision.

## Review an automated batch

The automated queue opens on committed code at HEAD. Local edits can’t cover up a
change you still need to read. The counts are outstanding lines across the
launch directory. The progress bar tracks just your current batch.

1. Start with the highlighted section or press **P** to plan a different
   batch. The default aims for 100 pending lines and finishes the last
   section, so the actual size can be a little larger.
2. Read the highlighted lines. **F** shows them in the full file. **D**
   shows the original patch, including code it replaced. Click an underlined
   patch number to return to that exact line in the section. Click the commit
   subject to see the messages behind the section.
3. Use **T** to look for tests and references. It searches for selected text
   or the section’s symbol. You can enter any literal phrase. Results are
   case sensitive, put tests first, and show up to 8 hits per file in the
   first 40 files. File links open the matching revision in a new tab.
4. Press **E** to review the remaining highlighted lines and advance. When
   the button says **Read on**, E pages through the section without marking
   anything. **R** toggles just a line or selection. **S** saves pending
   lines for later. **U** undoes the latest review action, even after a reload.
5. At the end, continue with the same filters, revisit saved sections or plan
   another batch. You can stop at any point. Review marks are saved as you go.

### What enters the queue

**Live code** follows Git blame. A line enters when its originating commit
subject starts with `[AI]`. The reviewer groups neighboring changes in file
order, including lines from multiple commits. It uses Python definitions
and statement boundaries, common declaration patterns and document headings
to keep sections readable. Sections span at most 24 lines. All eligible
lines count, including whitespace. Context lines are for reading only,
even in **Full file**. Open **Files** to review outside the batch.

A replacement gets the identity of the new line. Superseded origins stop
counting at HEAD, and their marks remain available in history. The Diff
view shows excerpts from the introducing commits, including omitted-line
counts and links to the complete files. If an origin is unavailable in
this scope, switch to **Focus** to review the source.

**Removals** covers a blind spot in blame. It finds zero-context Git diff
hunks that deleted lines without adding replacements, including whole files,
in reachable `[AI]` commits. You read the file as it was just before the
deletion. The queue tracks these historical events independently, even if
someone later restored the text. Reviewing them never marks the original
lines read in a live or historical file. Merges are compared to their first
parent. A mixed replacement hunk appears with its surviving additions
in **Diff** and doesn’t get a separate deletion entry.

### Choose what to read next

- **P** or **/** opens the planner. Filter by path, file type or originating
  commit. A path fragment matches anywhere. Click a result for an exact file.
  Pick about 40, 100, 250 or all matching lines. A commit filter only
  highlights that commit’s lines, even inside a mixed section.
- **Most changed** starts with source, then configuration, tests and docs.
  Within a group it favors files with more distinct pending AI commits,
  then more unread lines. Other orders favor recent changes, older work,
  short files or alphabetical paths. The file types are filename heuristics.
- **J / K** moves between sections without changing marks. **S** sets aside
  just the current plan’s pending targets. Open **saved for later** in the
  queue to bring them back. They still count toward outstanding work.
- Starting a different batch keeps one unfinished batch available under
  **Resume**. Live code and removals have separate plans. A refresh keeps
  sections whose Git origins still match. A surviving target keeps the
  cursor through automatic refreshes. Changed sections return to the pool
  for future batches, without awarding review credit.

### Keep up with new commits

The first queue visit sets a checkpoint at the current branch tip. After
new commits arrive, use **since** in the sidebar to compare both queues.
The comparison uses Git ancestry, so it includes older work newly brought
in by a merge. Choose a queue to plan just that work. Counts include saved
sections. The planner normally leaves these aside until you choose the
saved-only filter.

Open the activity chart at the bottom of the queue and choose **Branch
checkpoint** to compare against any reachable commit. **Use current HEAD**
and **Save checkpoint** move the baseline without changing any marks.
After a history rewrite you can choose a new reachable checkpoint.

Activity shows seven local calendar days of review actions in this
workspace. Undo removes an action from the chart. Reopening and reviewing
a line again records another review. Coverage below the chart measures
the actual marks in each queue. Existing marks from before activity
tracking count toward coverage and have no recorded date.

## Keyboard and navigation

Press **?** for the shortcut guide. The main keyboard actions are

| Keys | Action |
| --- | --- |
| **Q** | Return to the queue or toggle its sidebar |
| **A**, **Shift+Enter** | Toggle the open file in the selected queue, or add the first file search match |
| **[**, **]** | Previous or next guide link or queued file |
| **G** | Select the current guide passage or its suggested replacement |
| **Shift+Enter** in the reader | Finish a queued file without changing review marks |
| **L**, **Shift+L** | Link or unlink selected lines on a pinned comment |
| **P**, **/** | Plan a batch in the queue |
| **J**, **K** | Next or previous section, or unread block in Files |
| **E**, **S**, **U** | Read on or review and advance, save for later, undo |
| **F**, **D**, **T** | Full file, original diff, tests and references |
| **↑**, **↓**, **Shift+↑/↓** | Move the cursor or extend and shrink a line selection |
| **Ctrl+A**, **Esc** | Select all displayed source lines or clear them. Press Esc again to deselect a pinned comment |
| **R** | Toggle the cursor line, selected lines or hovered line |
| **C**, **Ctrl+Enter** | Add or edit a comment, save it |
| **Ctrl+Shift+E**, **Ctrl+Shift+G**, **Ctrl+Shift+Y** | Files, Commits, Comments |
| **Ctrl+Shift+M** | Toggle the history graph |
| **B**, **W**, **H** | Toggle sidebar, line wrapping, commit hashes |
| **Z** | Maximize the reader or restore navigation |

Click a line to set the cursor or drag to select text. **R** finishes the
unread AI lines in a mixed selection. If all eligible lines are reviewed,
it reopens them. Click **AI** or **✓** within a selection to choose the
direction explicitly. Dragged text takes priority over the cursor. In Files,
before placing a cursor or after **Esc**, R acts on the line under the mouse.
Local edits and human-authored lines are excluded from review marks.

## Browse files and history

- [Files](http://127.0.0.1:8765/?view=files) reads the working tree,
  including local edits. Press **/** to filter paths and **Enter** to open
  the first match. **Unreviewed only** hides files with no pending lines.
  Folder percentages include all previewable lines under that directory.
  **Queue file** adds the path to the selected file queue without navigating.
- A sidebar shortcut opens the requested view or collapses it if already
  open. Drag the divider or focus it and use **← / →** to resize.
- **Commits** lists reachable commits. Choose one to inspect its message,
  changed files and metadata. **Lines** and **File %** cover the whole file
  in the current view. **Commit %** covers the surviving AI lines from that
  commit in that file. **Queue commit** targets that commit’s live code.
- **History** shows parents before children, oldest at left. Amber nodes
  indicate AI commits. Rings show origins of selected lines. Hover a node
  or use **← / →** in the graph for details. Click or press **Enter** to
  open that commit in the sidebar.
- Click a short or full commit hash in the details to browse that snapshot.
  The URL includes the revision. **Working tree** returns to local files.
  Links retain the current path when possible. Git’s HEAD, index and working
  files stay untouched. Text search uses the displayed commit, or HEAD when
  browsing the working tree.

## Follow up on comments

- Select lines and press **C**. If another comment overlaps, use **↑ / ↓**
  and **Enter** to edit it, or **A** to add another. Save with **Ctrl+Enter**.
  Purple markers indicate pending comments. In a batch, notes are anchored
  to the displayed snapshot, including the parent of a removal.
- **Ctrl+Shift+Y** opens Comments. Choose surviving comments across the
  directory or just the current file. When browsing history, **Written at
  this commit** limits the list to comments created in that revision.
  **Edit** retains the anchors. **Delete** requires confirmation and removes
  a comment from every snapshot.
- Star an important comment to keep it available after a rewrite.
  **Show important outside scope** adds a separate group with the saved
  path and range where necessary. In-scope stars appear normally.

### Export selected comments

1. Choose a scope. Pending comments in scope start checked. Outside
   comments start unchecked. Use the checkboxes, **All** or **None** to
   choose what to export. Following a link to another file keeps your
   choices within the same scope. Resolved comments stay excluded until reopened.
2. Click **Export**. In the preview, choose **In-scope links** (the default)
   or **All links**.
   For example, a comment on both an implementation and a test appears once
   in **Current file**. The first option exports just this file’s locations.
   The second includes the test and implementation locations in the current
   snapshot. Neither option changes the checked comments. An explicitly
   checked outside comment with no in-scope links exports as text alone
   with **In-scope links**.
3. Check the repository-relative paths, line numbers and comment text,
   then click **Copy**. The tab remembers the link option for this workspace.
   When browsing history, the sidebar and preview both warn that line
   numbers may differ from the working tree. The export includes the revision.

### Verify a possible fix

In the queue, click **comments to verify**, or choose **No surviving
lines** in working-tree Comments. This list includes starred and resolved
comments that have lost every matching line. Partial matches stay in the
usual list with their surviving lines. Verification is separate from export.

1. **Compare** shows original lines in purple and nearby changes in green.
   A deletion shows the surrounding code or indicates the file is gone.
   **More context** expands each side from 2 to 20 lines. File links open
   the full file at the relevant line in another tab.
2. When Git can identify the commits that changed the lines, choose one to
   inspect the file immediately after it. Switch back to **Working tree** to
   see its current state.
3. Decide whether to **Resolve**, **Reopen**, or mark the comment important
   with **☆**. You can star a comment in the list or in **Compare** even
   after a file is deleted. Use **← / →** for the other comments.

### Link one comment to several sections

1. In working-tree **Comments**, click a pending comment’s file and line
   numbers to pin it and select that exact range in the reader. **Link lines**
   pins a comment without moving the cursor, including a comment under
   **No surviving lines**. In **Compare**, **Link here…** jumps to the
   nearby working-tree block. A star is optional.
2. Browse files in the same tab. Click a line, extend with **Shift+↑/↓**,
   or drag across code. Press **L** or choose **Add link** to attach the
   selection. Repeat for other sections or files. Strong purple markers
   show the pinned comment’s lines.
3. **Shift+L** or **Unlink** immediately removes the links within your
   selection. The selection stays in place. Press **L** to link the full
   selection again. Removing the middle of a range splits it into two.
   **Replace…** asks for confirmation before replacing all active links.
4. Click the pinned text to find its card. Click **Deselect** on the card
   or above the reader to stop linking without changing any links. In the
   reader, **Esc** clears selected lines, then **Esc** deselects the comment.
   Pinning and deselecting leave the export checkboxes alone.

The original lines are the ones you commented on at creation. Active links
start on those same lines and determine where the comment appears now.
**Original** lets you compare the initial lines even after changing links.
Unlinking the last line keeps the comment under **No surviving lines**,
where you can compare the code, attach new lines or resolve it.

Comments on committed lines follow blame origins. For working-tree
comments, the original excerpts can come from several commits. Uncommitted
lines use a text fingerprint, file path and occurrence number in the same
worktree. Matching repeated text after a rename or reorder is approximate.
Text that disappeared before being committed cannot be reconstructed.

## Storage and limits

- SQLite lives at `source-reviewer.sqlite3` in the directory printed by
  `git rev-parse --path-format=absolute --git-common-dir`. Linked worktrees
  share marks, comments and reading guides. Separate clones are independent.
  The browser remembers the layout, current and previous batches, deferred
  targets and branch checkpoints locally for the current server origin.
  Named file queues and their bookmarks are local to this browser, launch
  directory and branch or historical snapshot. Queue membership uses paths.
  Other tabs share the lists and can choose different active queues.
- A live mark stores the full SHA, original repository path and line from
  blame. A removal mark stores the deleting SHA, parent path and line.
  Line moves and renames retain credit when Git preserves the origin.
  Rewritten commits get fresh identities.
- The server validates explicit ranges and records a whole review action in
  one SQLite transaction. Undo restores only those identities and applies
  to the latest action in the shared database when it belongs to this
  workspace. A conflicting edit or stale undo is rejected.
- The existing `marks`, `comments` and `important_comments` tables are
  compatible. `review_actions`, `removal_marks`, `comment_links` and `review_guides` are created
  on first use. The original anchors stay in `comments`. When a comment is
  linked again, `comment_links` holds its active anchors.
  The journal stores compact ranges of origins, without source contents.
  Each guide stores the authored Markdown, parsed document, publication
  directory relative to the repository root, commit and edition. The
  publishing workspace ID keeps existing browser bookmarks working.
  The reader gets linked code from Git on demand.
  On startup and when loading the reviewer, existing tables are checked
  read-only against `SCHEMA` in `server.py`, `decisions.py` and `guides.py`. Absent tables
  are normal. A mismatch produces a terminal warning and a banner. Back up
  the database before a one-time migration. There is no automatic migration.
- The server uses `git ls-tree`, `git blame` and commit diffs for snapshots.
  Working-tree browsing uses the tracked files and current blame.
  `watchfiles` monitors local files and Git metadata. Visible tabs poll
  `/version` every 1.5 seconds for changes to HEAD, files and review data.
- Only regular tracked files under the launch directory are previewed.
  Binary files, files over 1 MiB, symlinks, submodules and conflicted index
  entries have no working-tree preview. The queue covers previewable
  committed text. Activity lists unavailable file previews. The reader
  can browse commits reachable from HEAD or from a guide's original
  commit within the current review scope.
- The server binds to IPv4 loopback without authentication. Other users on
  the same machine may be able to reach it. Use it on a trusted machine.

## Tests

Run from the repository root. The tests create disposable Git repositories
and databases.

```sh
uv run --with pygments --with watchfiles tools/source-reviewer/test_server.py
uv run tools/source-reviewer/test_guide.py
```

For the optional end-to-end suite, install Chromium or Google Chrome on
your PATH, then run `uv run tools/source-reviewer/test_browser.py`.
This script uses Playwright in its own uv environment and serves a temporary
repository on a loopback port.
