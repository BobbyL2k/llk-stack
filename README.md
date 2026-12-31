# LLK Stack

## Choose a setup

Use a **direct clone** for one checkout. Use a **parent workspace** to keep
several branches open side by side and share agent skills across them.

Both setups use Git, Make, and uv with Python 3.15. Replace `<repo-url>` with
the repository URL. In each checkout, `make check` syncs dependencies, runs
Ruff and ty, and runs the tests.

### Option 1. Direct clone

```sh
git clone "<repo-url>" llk-stack
cd llk-stack
make check
```

Open `llk-stack/` as your workspace. It is the repository root. Agents use
`.agents/skills/` directly, so you can edit and version skills there without
copying them.

### Option 2. Parent workspace with sibling worktrees

Keep the primary clone in `main/` and put each additional worktree beside it.
The directory name `main` is independent of the checked-out branch.

```sh
mkdir llk-stack
cd llk-stack
git clone "<repo-url>" main
make -C main check
make -C main skills-export
make -C main vscode
code llk-stack.code-workspace
```

The export creates `.agents/skills/` in the parent for agents working across
checkouts. It requires rsync with `--mkpath` support. You can also create a
parent `AGENTS.md` for shared workspace guidance. Both live outside Git.

For initial setup, `make -C main vscode` requires Git's primary checkout in
`main/` so it skips direct clones. Once the parent contains
`llk-stack.code-workspace`, run the target from any sibling worktree.

| Command | Packages and tools shown as workspace folders |
| --- | --- |
| `make vscode` | Current worktree |
| `make vscode WORKTREE=example` | The `example/` worktree, selected by directory name |
| `make vscode WORKTREE=all` | All sibling worktrees |

- Open `llk-stack.code-workspace` to see folders grouped by worktree, starting
  with `main/`. Each selected worktree lists packages (for example,
  `main / llm-client`) and then tools, sorted alphabetically within each
  directory, before its root. All worktree roots stay visible, followed by
  the shared parent folder.
- Each checkout's Git-ignored `.vscode/settings.json` excludes `packages/*`
  and `tools/*`. Both directories stay visible with their contents hidden,
  even when opening that checkout directly. Individual package and tool roots
  in the workspace keep their own settings.
- The parent's `.vscode/settings.json` hides duplicate checkout entries in
  Explorer under the parent folder only. Opening the parent directory directly
  also hides those checkouts.

Rerun the target after adding or removing packages, tools, or worktrees. It
replaces the workspace folder list and refreshes the checkout exclusions in
`files.exclude` while preserving unrelated settings. All generated files must
use plain JSON.

From `llk-stack/`, create a sibling worktree on a new branch and check it.

```sh
git -C main worktree add -b feature/example ../example
make -C example vscode
make -C example check
```

```text
llk-stack/
├── AGENTS.md          # Optional shared guidance
├── .agents/skills/    # Shared workspace copy
├── main/              # Primary clone
│   └── .agents/skills/
└── example/           # Worktree on feature/example
    └── .agents/skills/
```

Run Git and Make in the checkout you want to change, or use `-C` from the
parent as shown above.

## Share skills between a checkout and the parent

Run these optional commands from the checkout root in the parent workspace setup.

| Command | Source | Destination |
| --- | --- | --- |
| `make skills-import` | Parent `../.agents/skills/` | Repository `.agents/skills/` |
| `make skills-export` | Repository `.agents/skills/` | Parent `../.agents/skills/` |

Add `DRY_RUN=1` to preview either command. The source wins when files differ.
Review edits on both sides before copying. Files found only at the destination
stay in place, so remove or rename obsolete files on both sides manually.
The targets skip Git metadata, virtual environments, Python caches, and symlinks
that point outside the skills directory.

After editing shared skills, run `make skills-import` and review `git status --short -- .agents/skills/`.
Run `make skills-export` to share repository updates with the parent workspace.
Neither command stages or commits changes.

## Contributions

We do not accept contributions to this repository. Feel free to fork it.

## License

LLK Stack is licensed under the [Apache License, Version 2.0](LICENSE).
