# MKGRAG standalone (Graph RAG API)

FastAPI service: `POST /graph-rag/search` and related routes, plus the **`mkgrag_rag`** library (in-memory or Neo4j, synthetic B-roll seed). Graph neighborhoods for the UI use **Neo4j Bolt** via the Next.js app (`/api/graph/bolt-*`), not JSON from search.

## Relationship to the MAM monorepo

This directory is a **portable extract** of the MKGRAG PoC from [media-asset-management-demo](https://github.com/josephmcguire/media-asset-management-demo). The canonical library source is **`packages/mkgrag-rag/`** in that repo.

After changing the library in the monorepo, refresh this template:

```bash
# From monorepo root
./scripts/sync-mkgrag-standalone-template.sh
```

To **publish a new GitHub repository** (copies this folder + `LICENSE` + docs + perf script):

```bash
./scripts/export-mkgrag-github-repo.sh ../media-mkgrag
```

See **`docs/MKGRAG_STANDALONE_REPO.md`** in the monorepo for full steps (`gh repo create`, remotes, subtree alternative).

## Run locally

```bash
cp .env.example .env
uv sync --extra dev
uv run uvicorn mkgrag_api.main:app --reload --port 8088
```

- http://127.0.0.1:8088/docs — OpenAPI (summaries and schema field descriptions track the live API)
- http://127.0.0.1:8088/graph-rag/health  

For graph visualization, use the web UI’s Neo4j Bolt routes or Neo4j Browser against the published Bolt port (see `docs/MKGRAG.md` and `docs/NEO4J_CYPHER.md`).

## Docker

```bash
docker compose up --build
```

API health: `GET http://127.0.0.1:8088/health` (also used for container healthchecks; first start allows up to ~120s for embedding warmup).

**Neo4j** (optional profile `mkgrag`):

```bash
docker compose --profile mkgrag up -d --build
```

Set on the API (e.g. in `.env` next to compose, or export before `up`):

- `MKGRAG_BACKEND=neo4j`
- `NEO4J_URI=bolt://neo4j:7687`
- **`NEO4J_BOLT_AUTH_DISABLED=1`** (default in `.env.example`; Neo4j compose defaults to **`NEO4J_AUTH=none`** on a new volume)
- `NEO4J_USER` / `NEO4J_PASSWORD` — leave password empty when auth is off; if you use `NEO4J_AUTH=neo4j/mkgraglocal`, set the matching password and `NEO4J_BOLT_AUTH_DISABLED=0`

**Ollama / Whisper** from the API container to services on your host (Docker Desktop): use `OLLAMA_BASE_URL=http://host.docker.internal:11434` (and similarly for `WHISPER_BASE_URL`) so `/graph-rag/health` probes resolve.

### Bulk synthetic “YouTube-shaped” seed (Neo4j)

Legal/synthetic metadata only (no real YouTube API or copyrighted content). Videos use ids `synthetic:yt:…` and dataset **`catalog`** by default.

```bash
export NEO4J_URI=bolt://127.0.0.1:17687
export NEO4J_BOLT_AUTH_DISABLED=1    # default compose: no DB auth
# Password mode: export NEO4J_PASSWORD=… and NEO4J_BOLT_AUTH_DISABLED=0

# Replace prior bulk rows, then insert 400 videos:
make seed n=400

# Append 200 more videos with random ids (does not delete existing rows):
make add n=200
```

CLI equivalent: `uv run mkgrag-seed-neo4j seed --count 400` / `add --count 200`. Override defaults with `n`, `N`, or `COUNT` (e.g. `make seed COUNT=50`).

See [docs/NEO4J_CYPHER.md](docs/NEO4J_CYPHER.md) for schema notes (vertex properties, business keys).

## Web UI (Next.js)

This repo includes [`web/`](web/): search against `/graph-rag/*` and **Neo4j Bolt** graph exploration via the official **Neo4j JavaScript driver** in server-only Route Handlers (`/api/graph/bolt-neighborhood`, `/api/graph/bolt-search`, `/api/graph/bolt-full-graph`).

```bash
cp web/.env.example web/.env.local
# Set NEXT_PUBLIC_MKGRAG_API_URL and, for Bolt, NEO4J_URI (e.g. bolt://127.0.0.1:17687)
make web-install
make web-dev
```

Then open http://localhost:3000 . Bolt credentials must stay **server-side** (no `NEXT_PUBLIC_*` for passwords).

For graph exploration with Neo4j Browser or other Bolt tools, connect to `bolt://127.0.0.1:17687` (published Bolt port) and database `neo4j`. With the default **no-auth** compose setup, connect **without** credentials (or as your client allows for “no authentication”). With password mode, use user `neo4j` and your `NEO4J_AUTH` password.

## Testing

From the repo root (same commands as CI):

```bash
# Python: unit + Schemathesis API contract tests, ≥99% coverage on mkgrag_api + mkgrag_rag
uv run pytest tests -m "unit or api_schema" -q --cov=mkgrag_rag --cov=mkgrag_api --cov-fail-under=99

# Lint / format (API + tests only; mkgrag_rag is excluded from Ruff in pyproject)
uv run ruff check mkgrag_api tests && uv run ruff format --check mkgrag_api tests

# Next.js (web/)
cd web && npm ci && npm run test:cov
```

CI runs these steps in [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Neo4j persistence is tested with **mocked** Bolt drivers in `tests/` (no Neo4j container required). See [`tests/README.md`](tests/README.md) for a module map and markers.

## License

Apache-2.0 (see `LICENSE` in exported repos; the export script copies it from the monorepo).
