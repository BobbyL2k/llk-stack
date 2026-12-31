"""Generate VS Code files for the parent workspace and its sibling checkouts."""

import glob
import json
import os
import subprocess
from pathlib import Path


def workspace_folders(root: Path) -> list[dict[str, str]]:
    output = subprocess.check_output(["git", "worktree", "list", "--porcelain", "-z"])
    checkouts = []
    for field in os.fsdecode(output).split("\0"):
        if field.startswith("worktree "):
            checkout = Path(field.removeprefix("worktree "))
            if checkout.parent == root and (checkout / ".git").exists():
                checkouts.append(checkout)
    folders = []
    for checkout in sorted(checkouts, key=lambda p: (p.name != "main", p.name)):
        for package in sorted(checkout.glob("packages/*")):
            if package.is_dir() and not package.name.startswith("."):
                folders.append(
                    {
                        "name": f"{checkout.name} / {package.name}",
                        "path": package.relative_to(root).as_posix(),
                    }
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
    root = Path.cwd().parent
    workspace = root / "llk-stack.code-workspace"
    settings = root / ".vscode" / "settings.json"
    workspace_config = read_config(workspace)
    folder_config = read_config(settings)
    previous = checkout_patterns(workspace_config.get("folders", []))
    workspace_config["folders"] = workspace_folders(root)
    # The standalone package roots remain visible in the multi-root workspace.
    settings_config = workspace_config.setdefault("settings", {})
    settings_config.setdefault("files.exclude", {})["packages"] = True
    current = checkout_patterns(workspace_config["folders"])
    excludes = folder_config.setdefault("files.exclude", {})
    for pattern in previous - current:
        if excludes.get(pattern) is True:
            del excludes[pattern]
    for pattern in sorted(current):
        excludes.setdefault(pattern, True)
    write_config(settings, folder_config)
    write_config(workspace, workspace_config)


if __name__ == "__main__":
    main()
