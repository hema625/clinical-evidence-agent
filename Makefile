.PHONY: help install test lint fmt check up down logs serve ingest demo clean

VENV := .venv
PY   := $(VENV)/bin/python
PIP  := $(VENV)/bin/pip

help:  ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

$(VENV):
	python3 -m venv $(VENV)

install: $(VENV)  ## Create .venv and install the package with dev extras
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

test:  ## Run the test suite (no network, no secrets required)
	$(PY) -m pytest

lint:  ## Lint + format check
	$(VENV)/bin/ruff check .
	$(VENV)/bin/ruff format --check .

fmt:  ## Auto-format and auto-fix
	$(VENV)/bin/ruff format .
	$(VENV)/bin/ruff check --fix .

check: lint test  ## The mechanical definition of "milestone done"

up:  ## Start Postgres (pgvector) in the background
	docker compose up -d postgres

down:  ## Stop containers
	docker compose down

logs:  ## Tail container logs
	docker compose logs -f

serve:  ## Run the API locally with reload
	$(VENV)/bin/uvicorn agent.api:app --reload

ingest:  ## Fetch the guideline corpus and embed it (M1)
	$(PY) -m ingestion.fetch_guidelines && $(PY) -m ingestion.chunk_and_embed

demo:  ## One real end-to-end query against live APIs — COSTS MONEY, excluded from CI (M2+)
	$(PY) -m agent.demo

clean:  ## Remove caches and the virtualenv
	rm -rf $(VENV) .pytest_cache .ruff_cache **/__pycache__
