# Default bump type
BUMP ?= patch

.PHONY: tag sync verify publish publish-dry-run git-hooks

sync:
	@skills/knowledge/scripts/sync-contract.sh
	@skills/development/scripts/sync-contract.sh
	@skills/evaluation/scripts/sync-contract.sh

verify:
	@skills/knowledge/scripts/sync-contract.sh --check
	@skills/development/scripts/sync-contract.sh --check
	@skills/evaluation/scripts/sync-contract.sh --check
	@skills/development/scripts/test-templates.sh
	@scripts/check-skill-descriptions.rb
	@scripts/test-skill-descriptions.sh
	@scripts/check-skill-portability.rb
	@scripts/test-skill-portability.sh
	@python3 scripts/check-marketplace.py
	@python3 -m unittest discover -s scripts/tests -p 'test_*.py'

git-hooks:
	@scripts/install-hooks.sh

publish-dry-run: verify
	@echo "配布検査に合格しました（公開・タグ作成なし）"

publish: publish-dry-run
	@python3 scripts/publish.py "$(TAG)"

tag:
	@if [ -n "$$(git status --porcelain)" ]; then \
		echo "Error: Working directory is not clean. Please commit or stash your changes."; \
		exit 1; \
	fi
	@LATEST_TAG=$$(git describe --tags --abbrev=0 2>/dev/null || echo "v0.0.0"); \
	echo "Latest tag: $$LATEST_TAG"; \
	VERSION=$$(echo $$LATEST_TAG | sed 's/^v//'); \
	MAJOR=$$(echo $$VERSION | cut -d. -f1); \
	MINOR=$$(echo $$VERSION | cut -d. -f2); \
	PATCH=$$(echo $$VERSION | cut -d. -f3); \
	if [ "$(BUMP)" = "major" ]; then \
		NEW_MAJOR=$$((MAJOR + 1)); \
		NEW_TAG="v$$NEW_MAJOR.0.0"; \
	elif [ "$(BUMP)" = "minor" ]; then \
		NEW_MINOR=$$((MINOR + 1)); \
		NEW_TAG="v$$MAJOR.$$NEW_MINOR.0"; \
	else \
		NEW_PATCH=$$((PATCH + 1)); \
		NEW_TAG="v$$MAJOR.$$MINOR.$$NEW_PATCH"; \
	fi; \
	echo "Creating new tag: $$NEW_TAG"; \
	git tag $$NEW_TAG; \
	echo "Tag $$NEW_TAG created successfully"
