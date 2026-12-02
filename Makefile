# `make check` runs lint, format check, types and tests for the whole repo.
.PHONY: check
check:
	uvx ruff@0.17.6 check .
	uvx ruff@0.17.6 format --check .
	cd src/backend && uv run mypy && uv run pytest -q
	cd src/agents && uv run mypy && uv run pytest -q
	uvx pytest -q tests/unit

# Local services (Postgres and Jaeger) from infra/compose.yaml (task T003).
COMPOSE = docker compose -f infra/compose.yaml

.PHONY: services-up services-check services-down
services-up:
	$(COMPOSE) up -d --wait
	python3 pipelines/check_services.py

services-check:
	python3 pipelines/check_services.py

services-down:
	$(COMPOSE) down
