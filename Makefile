.PHONY: check sync check-autofix
check sync check-autofix:
	@$(MAKE) --no-print-directory -C packages/llm-client $@

include make/skills.mk

# Make exports WORKTREE=<checkout name> or WORKTREE=all to the generator.
.PHONY: vscode
vscode:
	@uv run --python 3.15 make/vscode.py
