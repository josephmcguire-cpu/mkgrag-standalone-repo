# MKGRAG standalone — common tasks (uses uv; matches .github/workflows/ci.yml)
.DEFAULT_GOAL := help
UV ?= uv
PORT ?= 8088
RUFF_PATHS := mkgrag_api tests
# Bash for run/dev: background jobs + trap to stop API and Next.js together on Ctrl+C
SHELL := /bin/bash

.PHONY: help env-init dev-setup install sync sync-frozen lint format format-check test test-integration test-integration-neo4j test-integration-neo4j-no-auth check run dev run-api dev-api docker-build docker-up docker-up-build docker-mkgrag docker-whisper docker-down web-install web-dev web-test web-test-cov seed add clean

# Used by dev-setup for ollama pull (override: make dev OLLAMA_MODEL=llama3)
OLLAMA_MODEL ?= tinyllama

# Allowed browser origins for FastAPI CORS when using make dev / make dev-api.
# Includes :3001/:3002 so Next.js still works if :3000 is already in use. Override: DEV_API_CORS_ORIGINS=... make dev
DEV_API_CORS_ORIGINS ?= http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001,http://localhost:3002,http://127.0.0.1:3002,http://localhost:8088

help:
	@echo "Targets:"
	@echo "  make env-init           Create .env from .env.example if missing (Ollama + Whisper URLs)"
	@echo "  make install / sync     Install deps (dev extras) via uv"
	@echo "  make sync-frozen        uv sync --frozen --extra dev (CI lockfile parity)"
	@echo "  make lint               ruff check $(RUFF_PATHS)"
	@echo "  make format             ruff format $(RUFF_PATHS)"
	@echo "  make format-check       ruff format --check $(RUFF_PATHS)"
	@echo "  make test               unit + api_schema tests + mkgrag_rag + mkgrag_api coverage (same as CI)"
	@echo "  make test-integration   opt-in live Ollama + Whisper HTTP tests (runs dev-setup; needs ollama serve)"
	@echo "  make test-integration-neo4j  live Neo4j Bolt + factory + API health (NEO4J_URI; match NEO4J_BOLT_AUTH_DISABLED to server auth)"
	@echo "  make test-integration-neo4j-no-auth  live Bolt when Neo4j uses NEO4J_AUTH=none (fresh volume; see tests/README)"
	@echo "  make check              lint + format-check + test + web-test-cov"
	@echo "  make dev-setup          Ensure .env + web/.env.local (incl. NEO4J_* sync), Whisper stub, Ollama pull (see make dev)"
	@echo "  make run / dev          dev-setup then FastAPI (:$(PORT)) + Next.js; sets API_CORS_ORIGINS for :3000–:3002 + API"
	@echo "  make run-api / dev-api  API only (uvicorn reload; same CORS export as make dev)"
	@echo "  make docker-build       docker compose build"
	@echo "  make docker-up          docker compose up"
	@echo "  make docker-up-build    docker compose up --build"
	@echo "  make docker-mkgrag      compose --profile mkgrag up -d --build (API + Neo4j)"
	@echo "  make docker-whisper     compose --profile whisper up -d (HTTP :9000 health stub for WHISPER_BASE_URL)"
	@echo "  make docker-down        compose down (Neo4j volume kept; data removed only with down -v or docker volume rm)"
	@echo "  make web-install        npm install in web/ (Next.js UI)"
	@echo "  make web-dev            next dev in web/ (port 3000)"
	@echo "  make web-test           Vitest unit tests in web/"
	@echo "  make web-test-cov       Vitest with coverage (≥99% lines/branches on app, components, lib)"
	@echo "  make seed n=400         reset synthetic YouTube-shaped rows in Neo4j, insert N videos"
	@echo "  make add n=50           append N random synthetic videos (needs NEO4J_URI)"
	@echo "  make clean              remove local caches / build artifacts"

env-init:
	@if [ -f .env ]; then echo ".env already exists — merge OLLAMA_* / WHISPER_* from .env.example if needed"; \
	else cp .env.example .env && echo "Created .env (Ollama: http://127.0.0.1:11434 — run: ollama serve; Whisper stub: make docker-whisper)"; fi

# Prepare local dev so /graph-rag/health shows Ollama + Whisper as configured (needs Ollama listening on :11434 — ollama serve or Ollama.app).
dev-setup: env-init
	@touch .env
	@grep -q '^OLLAMA_BASE_URL=' .env 2>/dev/null || { echo 'OLLAMA_BASE_URL=http://127.0.0.1:11434' >> .env; echo "Appended OLLAMA_BASE_URL to .env"; }
	@grep -q '^OLLAMA_MODEL=' .env 2>/dev/null || { echo 'OLLAMA_MODEL=$(OLLAMA_MODEL)' >> .env; echo "Appended OLLAMA_MODEL to .env"; }
	@grep -q '^WHISPER_BASE_URL=' .env 2>/dev/null || { echo 'WHISPER_BASE_URL=http://127.0.0.1:9000' >> .env; echo "Appended WHISPER_BASE_URL to .env"; }
	@grep -q '^WHISPER_HEALTH_PATH=' .env 2>/dev/null || { echo 'WHISPER_HEALTH_PATH=/health' >> .env; echo "Appended WHISPER_HEALTH_PATH to .env"; }
	@grep -q '^NEO4J_URI=' .env 2>/dev/null || { \
		echo '' >> .env; \
		echo '# Neo4j — compose defaults to NEO4J_AUTH=none; clients use NEO4J_BOLT_AUTH_DISABLED=1' >> .env; \
		echo 'NEO4J_URI=bolt://127.0.0.1:17687' >> .env; \
		echo 'NEO4J_USER=neo4j' >> .env; \
		echo 'NEO4J_PASSWORD=' >> .env; \
		echo 'NEO4J_DATABASE=neo4j' >> .env; \
		echo 'NEO4J_BOLT_AUTH_DISABLED=1' >> .env; \
		echo "Appended NEO4J_* to .env for API and live integration tests"; }
	@test -f web/.env.local || { cp web/.env.example web/.env.local && echo "Created web/.env.local (API + Neo4j Bolt for graph routes)"; }
	@grep -q '^NEO4J_URI=' web/.env.local 2>/dev/null || { \
		echo '' >> web/.env.local; \
		echo '# Neo4j Bolt — server-only; used by /api/graph/bolt-* (compose: docker compose --profile mkgrag up -d)' >> web/.env.local; \
		echo 'NEO4J_URI=bolt://127.0.0.1:17687' >> web/.env.local; \
		echo 'NEO4J_USER=neo4j' >> web/.env.local; \
		echo 'NEO4J_PASSWORD=' >> web/.env.local; \
		echo 'NEO4J_DATABASE=neo4j' >> web/.env.local; \
		echo 'NEO4J_BOLT_AUTH_DISABLED=1' >> web/.env.local; \
		echo "Appended NEO4J_* to web/.env.local (compose profile mkgrag publishes Bolt on :17687)"; }
	@$(UV) run python scripts/sync_neo4j_env_web.py
	@echo "Starting Whisper health stub on :9000 (docker compose --profile whisper)..."
	@docker compose --profile whisper up -d whisper-stub 2>/dev/null && echo "  whisper-stub: up" || echo "  whisper-stub: skipped (start Docker, then: make docker-whisper)"
	@command -v ollama >/dev/null 2>&1 && { echo "Ensuring Ollama model $(OLLAMA_MODEL) is available..."; ollama pull $(OLLAMA_MODEL) >/dev/null && echo "  ollama pull $(OLLAMA_MODEL): OK"; } || echo "  ollama: optional — ollama CLI not in PATH (install from https://ollama.ai or use Ollama.app; keep OLLAMA_BASE_URL reachable for /graph-rag/health)"
	@grep -q '^API_CORS_ORIGINS=' .env 2>/dev/null || { echo '' >> .env; echo '# CORS for browser → API (make dev also exports this for uvicorn)' >> .env; echo 'API_CORS_ORIGINS=$(DEV_API_CORS_ORIGINS)' >> .env; echo "Appended API_CORS_ORIGINS to .env"; }
	@echo "Dev services: WHISPER_BASE_URL=http://127.0.0.1:9000  OLLAMA_BASE_URL=http://127.0.0.1:11434  (ensure Ollama is running on :11434)"
	@echo ""
	@echo "=== dev-setup: finished successfully ==="
	@echo "  Neo4j (Next Bolt) — sync-neo4j-env-web lines above: root .env and web/.env.local aligned for NEO4J_*"
	@echo "  Whisper stub      — http://127.0.0.1:9000 (if you saw whisper-stub: up; else start Docker, then: make docker-whisper)"
	@echo "  Ollama            — http://127.0.0.1:11434  model $(OLLAMA_MODEL) (ollama pull OK above = model ready)"
	@echo "  Next              — make dev   (API + Next.js; /graph-rag/health should show Ollama + Whisper when both are up)"
	@echo "=========================================="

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
	$(UV) run pytest tests -m "unit or api_schema" -q --cov=mkgrag_rag --cov=mkgrag_api --cov-fail-under=99

# Live HTTP probes (not in CI). Ensures .env URLs + Whisper stub; set MKGRAG_LIVE_* inside pytest.
test-integration: dev-setup
	@MKGRAG_LIVE_OLLAMA=1 MKGRAG_LIVE_WHISPER=1 MKGRAG_LIVE_SERVICES=1 $(UV) run pytest \
		tests/test_ollama_integration.py \
		tests/test_whisper_integration.py \
		tests/test_services_live_integration.py \
		-v --tb=short -m "ollama_live or whisper_live or services_live"

# Live Bolt + repository factory + /graph-rag/health (neo4j backend). Start DB: make docker-mkgrag.
# Set NEO4J_BOLT_AUTH_DISABLED=1 in .env when compose Neo4j uses NEO4J_AUTH=none; omit or 0 for password DBs.
test-integration-neo4j: dev-setup
	@MKGRAG_LIVE_NEO4J=1 NEO4J_URI="$${NEO4J_URI:-bolt://127.0.0.1:17687}" $(UV) run pytest tests/test_neo4j_live_integration.py -v --tb=short -m neo4j_live

# Neo4j must be started with NEO4J_AUTH=none on a fresh data volume; client auth is forced off in tests.
test-integration-neo4j-no-auth: dev-setup
	@MKGRAG_LIVE_NEO4J_NO_AUTH=1 NEO4J_URI="$${NEO4J_URI:-bolt://127.0.0.1:17687}" $(UV) run pytest tests/test_neo4j_live_no_auth_integration.py -v --tb=short -m neo4j_live_no_auth

check: lint format-check test web-test-cov

run dev: dev-setup
	@test -d web/node_modules || { echo >&2 "Missing web/node_modules — run: make web-install"; exit 1; }
	@echo "API http://127.0.0.1:$(PORT)  Web http://localhost:3000  (Ctrl+C stops both)"
	@set -m; \
	export API_CORS_ORIGINS='$(DEV_API_CORS_ORIGINS)'; \
	trap 'for p in $$(jobs -p); do kill $$p 2>/dev/null; done; wait 2>/dev/null || true' INT TERM EXIT; \
	$(UV) run uvicorn mkgrag_api.main:app --reload --port $(PORT) & \
	(cd web && npm run dev) & \
	wait

run-api dev-api:
	export API_CORS_ORIGINS='$(DEV_API_CORS_ORIGINS)'; \
	$(UV) run uvicorn mkgrag_api.main:app --reload --port $(PORT)

docker-build:
	docker compose build

docker-up:
	docker compose up

docker-up-build:
	docker compose up --build

docker-mkgrag:
	docker compose --profile mkgrag up -d --build

docker-whisper:
	docker compose --profile whisper up -d whisper-stub

docker-down:
	docker compose --profile mkgrag down

web-install:
	cd web && npm install

web-dev:
	cd web && npm run dev

web-test:
	cd web && npm run test

web-test-cov:
	cd web && npm run test:cov

# Bulk synthetic corpus (dataset=catalog, video_id prefix synthetic:yt:). Requires Neo4j, e.g.:
#   docker compose --profile mkgrag up -d
#   export NEO4J_URI=bolt://127.0.0.1:17687 NEO4J_BOLT_AUTH_DISABLED=1
# Password mode: also export NEO4J_PASSWORD=… and NEO4J_BOLT_AUTH_DISABLED=0
COUNT ?= $(or $(n),$(N),100)

seed:
	$(UV) run mkgrag-seed-neo4j seed --count $(COUNT)

add:
	$(UV) run mkgrag-seed-neo4j add --count $(COUNT)

clean:
	rm -rf .pytest_cache .ruff_cache htmlcov .coverage dist *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
