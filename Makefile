.PHONY: check sync check-autofix
check sync check-autofix:
	@$(MAKE) --no-print-directory -C packages/llm-client $@

include make/skills.mk

.PHONY: vscode
vscode:
	@uv run --python 3.15 make/vscode.py
