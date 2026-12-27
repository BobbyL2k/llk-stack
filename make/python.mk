.PHONY: check sync check-autofix

check: format_flags = --check --quiet --output-format concise
check: lint_flags = --quiet
check-autofix: lint_flags = --fix
check check-autofix: sync
	@failed=""; \
	uv run --no-sync ruff check --output-format concise $(lint_flags) || failed="$$failed lint"; \
	uv run --no-sync ruff format $(format_flags) || failed="$$failed format"; \
	if [ "$@" = check ] && [ -n "$$failed" ]; then \
		echo "Run 'make check-autofix' for formatting and safe lint fixes." >&2; \
	fi; \
	uv run --no-sync ty check --output-format concise || failed="$$failed types"; \
	uv run --no-sync pytest -q --tb=short || failed="$$failed tests"; \
	if [ -n "$$failed" ]; then \
		echo "$(notdir $(CURDIR)) failed:$$failed" >&2; \
		exit 1; \
	fi

sync:
	@uv sync --quiet --all-extras
