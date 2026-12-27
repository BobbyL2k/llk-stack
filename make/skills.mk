.PHONY: skills-import skills-export

# Directions are relative to the repository. Never delete destination-only files.
workspace_skills := $(abspath ../.agents/skills)
repo_skills := .agents/skills
copy_skills = rsync --recursive --checksum --executability --links --safe-links \
	--mkpath --out-format='%n%L' $(if $(filter 1,$(DRY_RUN)),--dry-run) \
	--exclude=.git --exclude=.venv --exclude=__pycache__ \
	--exclude=.pytest_cache --exclude=.ruff_cache

skills-import:
	@$(copy_skills) "$(workspace_skills)/" "$(repo_skills)/"

skills-export:
	@$(copy_skills) "$(repo_skills)/" "$(workspace_skills)/"
