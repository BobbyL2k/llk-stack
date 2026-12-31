"""Generate VS Code files for the parent workspace and its sibling checkouts."""

import glob
import json
import os
import subprocess
from pathlib import Path

PROJECT_DIRS = ("packages", "tools")


def workspace_checkouts(checkout: Path, workspace: Path) -> list[Path]:
    root = checkout.parent
    output = subprocess.check_output(
        ["git", "worktree", "list", "--porcelain", "-z"], cwd=checkout
    )
    fields = os.fsdecode(output).split("\0")
    # Only initial setup requires Git's primary checkout (listed first) in main/.
    if not workspace.is_file() and fields[0] != f"worktree {root / 'main'}":
        return []
    checkouts = []
    for field in fields:
        if field.startswith("worktree "):
            checkout = Path(field.removeprefix("worktree "))
            if checkout.parent == root and (checkout / ".git").exists():
                checkouts.append(checkout)
    return sorted(checkouts, key=lambda p: (p.name != "main", p.name))


def workspace_folders(checkouts: list[Path], focus: str) -> list[dict[str, str]]:
    folders = []
    for checkout in checkouts:
        if focus in ("all", checkout.name):
            for directory in PROJECT_DIRS:
                folders.extend(
                    {
                        "name": f"{checkout.name} / {project.name}",
                        "path": project.relative_to(checkout.parent).as_posix(),
                    }
                    for project in sorted(checkout.glob(f"{directory}/*"))
                    if project.is_dir() and not project.name.startswith(".")
                )
        folders.append({"path": checkout.name})
    folders.append({"path": "."})
    return folders


def checkout_patterns(folders: list[dict[str, str]]) -> set[str]:
    return {
        glob.escape(folder["path"])
        for folder in folders
        if folder.get("path") not in (None, ".") and "/" not in folder["path"]
    }


def read_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"Cannot update {path} as JSON: {error}") from error
    if not isinstance(config, dict):
        raise SystemExit(f"Expected a JSON object in {path}")
    return config


def write_config(path: Path, config: dict) -> None:
    if path.exists() and read_config(path) == config:
        return
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    checkout = Path(__file__).resolve().parents[1]
    root = checkout.parent
    workspace = root / "llk-stack.code-workspace"
    checkouts = workspace_checkouts(checkout, workspace)
    if not checkouts:
        print(
            "Skipping VS Code generation. Initial setup requires a primary checkout in main/."
        )
        return
    focus = os.environ.get("WORKTREE") or checkout.name
    choices = [path.name for path in checkouts] + ["all"]
    if focus not in choices:
        raise SystemExit(
            f"Unknown worktree {focus!r}. Choose from: {', '.join(choices)}"
        )
    settings = root / ".vscode" / "settings.json"
    workspace_config = read_config(workspace)
    folder_config = read_config(settings)
    previous = checkout_patterns(workspace_config.get("folders", []))
    workspace_config["folders"] = workspace_folders(checkouts, focus)
    # Migrate the previous workspace-wide exclusion without affecting other roots.
    settings_config = workspace_config.get("settings", {})
    old_excludes = settings_config.get("files.exclude", {})
    if old_excludes.get("packages") is True:
        del old_excludes["packages"]
        if not old_excludes:
            del settings_config["files.exclude"]
        if not settings_config:
            del workspace_config["settings"]
    current = checkout_patterns(workspace_config["folders"])
    excludes = folder_config.setdefault("files.exclude", {})
    for pattern in previous - current:
        if excludes.get(pattern) is True:
            del excludes[pattern]
    for pattern in sorted(current):
        excludes.setdefault(pattern, True)
    for checkout in checkouts:
        path = checkout / ".vscode" / "settings.json"
        config = read_config(path)
        checkout_excludes = config.setdefault("files.exclude", {})
        for directory in PROJECT_DIRS:
            if checkout_excludes.get(directory) is True:
                del checkout_excludes[directory]
            checkout_excludes[f"{directory}/*"] = True
        write_config(path, config)
    write_config(settings, folder_config)
    write_config(workspace, workspace_config)


if __name__ == "__main__":
    main()
