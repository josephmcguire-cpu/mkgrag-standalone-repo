# Multimedia Knowledge Graph + Graph RAG (MKGRAG PoC)

This PoC adds **transcript-backed segment search** with a **small knowledge-graph neighborhood** (Video, TranscriptChunk, Entity, Channel) and optional **Neo4j** persistence. MAM’s default **Chroma** and **Neo4j** catalog graph are unchanged.

## Docs and code (this standalone repo)

- **HTTP API:** [`mkgrag_api/routes.py`](../mkgrag_api/routes.py) (`/graph-rag/*`), OpenAPI at `/docs`.
- **Library:** [`mkgrag_rag/`](../mkgrag_rag/) — DTOs, scoring, memory + Neo4j repositories, synthetic seed.
- **Web UI:** [`web/`](../web/) — Next.js search and Neo4j Bolt graph routes.
- **Neo4j + Cypher:** [`docs/NEO4J_CYPHER.md`](NEO4J_CYPHER.md); [Neo4j docs](https://neo4j.com/docs/).

In the **MAM monorepo**, the historical paths are `services/api/mam_api/graph_rag_routes.py` and `packages/mkgrag-rag/`; export flow is described in `docs/MKGRAG_STANDALONE_REPO.md` there.

## Configuration

| Env | Purpose |
|-----|---------|
| `MKGRAG_BACKEND` | `memory` (default) or `neo4j` |
| `NEO4J_URI` | Bolt URI, e.g. `bolt://neo4j:7687` in Compose or `bolt://127.0.0.1:17687` on host (default published Bolt port) |
| `NEO4J_USER` / `NEO4J_PASSWORD` / `NEO4J_DATABASE` | Bolt user, password, logical DB (`neo4j` / `neo4j` defaults; password empty when auth off) |
| `NEO4J_BOLT_AUTH_DISABLED` | When `1`, drivers omit Bolt credentials (use with compose default `NEO4J_AUTH=none`) |
| `MKGRAG_AUTO_SEED_MEMORY` | Load synthetic corpus on first use (memory) |
| `MKGRAG_AUTO_SEED_NEO4J` | Insert synthetic vertices when Neo4j has no chunks for the dataset |
| `MKGRAG_DEFAULT_DATASET` | Default dataset label (memory auto-seed accepts `small` \| `medium` \| `large`; `catalog` falls back to `small` for seed) |
| `OLLAMA_*` / `WHISPER_*` | Optional LLM and ASR HTTP bases for search blurbs and `/graph-rag/health` |

Standalone repo Compose: `docker compose --profile mkgrag up -d --build` (see `docker-compose.yml`: Bolt **17687**, HTTP **17474**; **default `NEO4J_AUTH=none`** on a new volume — set `NEO4J_BOLT_AUTH_DISABLED=1` and empty `NEO4J_PASSWORD` in `.env`). For password auth, use `NEO4J_AUTH=neo4j/mkgraglocal`, matching `NEO4J_PASSWORD`, and `NEO4J_BOLT_AUTH_DISABLED=0`. Set `MKGRAG_BACKEND=neo4j` and `NEO4J_URI=bolt://neo4j:7687` (or host `bolt://127.0.0.1:17687`). Point optional **Whisper** at `WHISPER_BASE_URL` for `/graph-rag/health`.

## Data model (summary)

- **Vertices:** `Video`, `Channel`, `TranscriptChunk` (with `embedding` float list), `Entity`.
- **Logical edges:** `FROM_CHANNEL`, `HAS_CHUNK`, `MENTIONS` (memory subgraph; Neo4j seed stores `mention_entities` on chunks for small demos).
- **Stable IDs:** `chunk_id` = SHA-1 hex of `video_id:start_ms:end_ms` (see `mkgrag_rag.ids.make_chunk_id`).

## Legal / CI

- **Repository text** is **synthetic** only (superhero-shaped fixtures). Do not commit real studio transcripts.
- **CI** uses the **synthetic** corpus; large real YouTube corpora are **local/operator** only.
- **Performance benchmarks** are **manual** — see `tools/mkgrag-perf/search_bench.py` (not a PR gate).

## Tests (standalone repo)

| Area | Command / location |
|------|-------------------|
| **Python (CI)** | `uv run pytest tests -m "unit or api_schema" -q --cov=mkgrag_rag --cov=mkgrag_api --cov-fail-under=99` |
| **API contract** | Schemathesis: `tests/test_api_schemathesis.py` (OpenAPI → generated HTTP cases; app uses **memory** backend) |
| **Neo4j repository** | Mocked Bolt: `tests/test_neo4j_repository_mocked.py`; factory: `tests/test_factory.py`, `tests/test_factory_extra.py`; app state: `tests/test_mkgrag_api_state.py` |
| **Graph hydration** | `tests/test_graph_hydration.py` (property maps → `GraphRagState`) |
| **Bulk synthetic seed** | `tests/test_synthetic_youtube_bulk.py` (`mkgrag-seed-neo4j` / `make seed` helpers) |
| **Web** | `cd web && npm run test` or `npm run test:cov` (Bolt route handlers use mocked `neo4j-driver`) |

Details: [`tests/README.md`](../tests/README.md). A live Neo4j instance is **not** required for the default test suite.
