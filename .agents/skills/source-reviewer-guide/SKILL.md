---
name: source-reviewer-guide
description: Write, validate and add a new linked Markdown walkthrough to Source Reviewer when a user wants a guided code tour or a reading guide for asynchronous review.
---

# Source Reviewer guides

Turn the user's question into one continuous explanation. Trace a concrete
example from the entry point to the behavior the reader cares about. Link
to the evidence while explaining it. Include existing code, contracts,
callers, and tests where they help someone judge a change. Point out a
specific invariant, failure case, or open question worth checking.

## Choose the source

Run in the worktree containing the code you want to explain. Prefer its
repository root. If the user reviews a single package, run in that package
and make all links relative to it. The root reader sees all guides. A
package reader sees only guides published in or below its directory.
If the tool is missing in a feature worktree, invoke `guide.py` by absolute
path from the main checkout while keeping the feature worktree as your
current directory.

Every guide is pinned to one committed snapshot. Capture the SHA once so
the source, validation and publication agree if HEAD moves. Substitute a commit
reachable from HEAD when the user requests a particular revision.

```sh
rev=$(git rev-parse HEAD)
prefix=$(git rev-parse --show-prefix)
git show "$rev:${prefix}path/to/file" | nl -ba
```

The CLI warns on staged, unstaged or untracked
changes in the review directory. The CLI always reads the committed files.
If the warning appears, verify all line numbers with `git show` and tell
the user what is excluded. If the requested behavior exists only in local
edits, explain that limitation. Leave the working tree and index alone.

## Write the document

Use a short `#` heading for the title. Each Markdown link becomes a step
in reading order, including repeated visits to the same file. For example,

```markdown
# How does a request become a job?

Start at [the request handler](src/api.py#L22-L37). It returns an ID before
the job runs. Follow [the enqueue call](src/jobs.py#L81) and check which
fields survive a retry in [the test](tests/test_jobs.py#L44-L62).
```

Use real paths and inclusive, one-based ranges. Prefer focused ranges.
A bare file link opens the full file without selecting it. Encode spaces
as `%20` and literal `#` as `%23`. Only local, tracked, previewable files
are valid destinations. Keep external references as plain text. Code spans
and fences preserve Markdown links as literal examples.

## Validate and hand off

Write the guide to a temporary Markdown file outside the checkout. Run
these commands from the review directory, substituting the actual path.

```sh
uv run tools/source-reviewer/guide.py add /tmp/guide.md --rev "$rev" --dry-run
uv run tools/source-reviewer/guide.py add /tmp/guide.md --rev "$rev" --json
```

Use `-` to read stdin. Check the order reported by `--dry-run`, fix invalid
links and read the linked passages to confirm the explanation matches them.
When asked for a draft, stop after the dry run.

Publishing writes to the local review database shared by all linked
worktrees, even with the server stopped. Publish once. The same guide is
available in the main checkout after merging and removing a worktree.
Return the printed `url` as a clickable link and the guide ID.
Use `--port` on **add** for a custom server port. The user can also open
**Queue → Reading guides**. The reader can use **Read at** to follow
surviving lines and renames in later commits, inspect suggested replacements
and return to **Original**. The prose remains about the pinned revision.
If the pin is outside the current branch, the reader can compare it with
HEAD while Git still has the original commit. For a long-lived walkthrough
of squash-merged code, prefer the landed commit when available.
Leave review decisions and comment status to the reviewer.

The CLI only adds new guides. Each successful publication gets a new ID
and URL. For a revised walkthrough, validate the new document and add it
as a separate guide. Leave existing guides in place. The reviewer can
delete guides in **Queue → Reading guides**.
