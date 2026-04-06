# MKGRAG standalone — common tasks (uses uv; matches .github/workflows/ci.yml)
.DEFAULT_GOAL := help
UV ?= uv
PORT ?= 8088
RUFF_PATHS := mkgrag_api tests

.PHONY: help install sync sync-frozen lint format format-check test check run dev docker-build docker-up docker-up-build clean

help:
	@echo "Targets:"
	@echo "  make install / sync     Install deps (dev extras) via uv"
	@echo "  make sync-frozen        uv sync --frozen --extra dev (CI lockfile parity)"
	@echo "  make lint               ruff check $(RUFF_PATHS)"
	@echo "  make format             ruff format $(RUFF_PATHS)"
	@echo "  make format-check       ruff format --check $(RUFF_PATHS)"
	@echo "  make test               unit tests + mkgrag_rag coverage (same as CI)"
	@echo "  make check              lint + format-check + test"
	@echo "  make run / dev          API with reload on port $(PORT)"
	@echo "  make docker-build       docker compose build"
	@echo "  make docker-up          docker compose up"
	@echo "  make docker-up-build    docker compose up --build"
	@echo "  make clean              remove local caches / build artifacts"

install sync:
	$(UV) sync --extra dev

sync-frozen:
	$(UV) sync --frozen --extra dev

lint:
	$(UV) run ruff check $(RUFF_PATHS)

format:
	$(UV) run ruff format $(RUFF_PATHS)

format-check:
	$(UV) run ruff format --check $(RUFF_PATHS)

test:
	$(UV) run pytest tests -m unit -q --cov=mkgrag_rag --cov-fail-under=99

check: lint format-check test

run dev:
	$(UV) run uvicorn mkgrag_api.main:app --reload --port $(PORT)

docker-build:
	docker compose build

docker-up:
	docker compose up

docker-up-build:
	docker compose up --build

clean:
	rm -rf .pytest_cache .ruff_cache htmlcov .coverage dist *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
