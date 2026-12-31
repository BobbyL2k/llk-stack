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

For VS Code, `make -C main vscode` runs the generator through uv and creates two files:

- Open `llk-stack.code-workspace` to see folders grouped by worktree, starting
  with `main/`. Each group lists the directories under `packages/` alphabetically
  (for example, `main / llm-client`), followed by the worktree root. The shared
  parent folder comes last. The workspace hides the duplicate `packages/`
  folder under each checkout. Opening a checkout directly still shows it.
- The parent's `.vscode/settings.json` hides duplicate checkout entries in
  Explorer under the parent folder only. Opening the parent directory directly
  also hides those checkouts.

Rerun the target after adding or removing packages or worktrees. It replaces the workspace
folder list and refreshes the checkout exclusions in `files.exclude` while
preserving unrelated settings. Both files must use plain JSON.

From `llk-stack/`, create a sibling worktree on a new branch and check it.

```sh
git -C main worktree add -b feature/example ../example
make -C main vscode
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
