.PHONY: check sync check-autofix
check sync check-autofix:
	@$(MAKE) --no-print-directory -C packages/llm-client $@

include make/skills.mk
