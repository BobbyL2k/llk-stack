---
name: python-project-setup
description: Use when creating a Python package in llk-stack or updating its layout, packaging, typing, dependencies, or Make targets.
---

# Python packages

Use `packages/llm-client` at the repository root as the reference package.

- Create `packages/<distribution>/` using a hyphenated distribution name. Convert hyphens to underscores for the import name, e.g. `llm-client` becomes `llk_stack.llm_client`.
- Use `src/llk_stack/<import_name>/` with `__init__.py` and an empty `py.typed`. Type all packages. Leave `llk_stack/` itself as an implicit namespace so distributions can share it.
- Use uv and `uv_build`. Set `module-name = "llk_stack.<import_name>"` under `[tool.uv.build-backend]`. Match the repository's Python version (currently `3.15` in `.python-version` and `>=3.15` in `requires-python`).
- Keep runtime dependencies minimal. Use `uv add --dev pytest ruff ty` and retain the package's `uv.lock`. Put tests in `tests/`.

## Commands and verification

Include `../../make/python.mk` in the package Makefile and register the package in the repository root `Makefile` so the same targets work at both levels.

- `make sync` installs all extras and development tools.
- `make check` runs Ruff lint and format checks, ty, and pytest without editing source. Keep diagnostics concise and report every failed stage.
- `make check-autofix` applies safe Ruff fixes before formatting, then runs ty and pytest. Follow with `make check` to verify the result.

Build a wheel with `uv build --wheel`. Verify the namespaced import from the wheel and confirm that the package contains `py.typed`.
