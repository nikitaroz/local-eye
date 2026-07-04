SHELL := /bin/sh
UV := UV_CACHE_DIR=.uv-cache uv
MISE := mise exec --
PYTEST_ARGS ?=
RECENT_MATTER_LIMIT ?= 300
EVENT_LIMIT ?= 25
MIN_MATTERS ?= 75
MAX_MATTERS ?= 125
ASK_QUESTION ?= What current Austin rules apply to short-term rentals?
ATTACHMENT_LIMIT ?= 25
ATTACHMENT_MAX_MB ?= 15

.PHONY: deps-up deps-down api-install api-dev api-migrate api-migrate-reset api-test api-format api-lint api-typecheck web-install web-install-browsers web-dev web-test web-lint web-typecheck lint typecheck format-check smoke ingest-current-code ingest-legistar-samples save-legistar-sample legistar-smoke ingest-legistar-live extract-attachments retrieval-smoke ask-smoke eval

deps-up:
	docker compose up -d postgres

deps-down:
	docker compose down

api-install:
	cd apps/api && $(UV) sync --group dev

api-dev:
	cd apps/api && $(UV) run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

api-migrate:
	cd apps/api && $(UV) run alembic upgrade head

api-migrate-reset:
	cd apps/api && $(UV) run alembic downgrade base && $(UV) run alembic upgrade head

api-test:
	cd apps/api && $(UV) run pytest $(PYTEST_ARGS)

api-format:
	cd apps/api && $(UV) run ruff format app tests

api-lint:
	cd apps/api && $(UV) run ruff check app tests

api-typecheck:
	cd apps/api && $(UV) run mypy app

web-install:
	$(MISE) npm install

web-install-browsers:
	PLAYWRIGHT_BROWSERS_PATH=$(CURDIR)/.cache/ms-playwright $(MISE) npx playwright install chromium

web-dev:
	$(MISE) npm run dev:web

web-test:
	PLAYWRIGHT_BROWSERS_PATH=$(CURDIR)/.cache/ms-playwright $(MISE) npm run test:web

web-lint:
	$(MISE) npm run lint:web

web-typecheck:
	$(MISE) npm run typecheck:web

lint: api-lint web-lint

typecheck: api-typecheck web-typecheck

format-check:
	cd apps/api && $(UV) run ruff format --check app tests

smoke: api-test web-test

ingest-current-code:
	cd apps/api && $(UV) run python -m app.cli ingest-current-code

ingest-legistar-samples:
	cd apps/api && $(UV) run python -m app.cli ingest-legistar-samples

save-legistar-sample:
	cd apps/api && $(UV) run python -m app.cli save-legistar-sample --recent-matter-limit $(RECENT_MATTER_LIMIT) --event-limit $(EVENT_LIMIT) --min-matters $(MIN_MATTERS) --max-matters $(MAX_MATTERS)

legistar-smoke:
	cd apps/api && $(UV) run python -m app.cli save-legistar-sample --recent-matter-limit 25 --event-limit 3 --min-matters 5 --max-matters 10

ingest-legistar-live:
	cd apps/api && $(UV) run python -m app.cli ingest-legistar-live --recent-matter-limit $(RECENT_MATTER_LIMIT) --event-limit $(EVENT_LIMIT) --min-matters $(MIN_MATTERS) --max-matters $(MAX_MATTERS)

extract-attachments:
	cd apps/api && $(UV) run python -m app.cli extract-attachments --limit $(ATTACHMENT_LIMIT) --max-mb $(ATTACHMENT_MAX_MB)

retrieval-smoke:
	cd apps/api && $(UV) run python -m app.cli retrieval-smoke

ask-smoke:
	cd apps/api && $(UV) run python -m app.cli ask-smoke "$(ASK_QUESTION)"

eval:
	@echo "Not implemented until Phase 8"
