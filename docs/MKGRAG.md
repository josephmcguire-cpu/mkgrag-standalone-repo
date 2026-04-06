# Multimedia Knowledge Graph + Graph RAG (MKGRAG PoC)

This PoC adds **transcript-backed segment search** with a **small knowledge-graph neighborhood** (Video, TranscriptChunk, Entity, Channel) and optional **ArcadeDB** persistence. MAM’s default **Chroma** and **Neo4j** catalog graph are unchanged.

## Docs and code

- **HTTP routes:** [`services/api/mam_api/graph_rag_routes.py`](../services/api/mam_api/graph_rag_routes.py) (`/graph-rag/*`).
- **Library:** [`packages/mkgrag-rag/mkgrag_rag/`](../packages/mkgrag-rag/mkgrag_rag/) (DTOs, scoring, memory + Arcade repositories, synthetic seed).
- **Web UI:** [`apps/web/src/app/graph-rag/page.tsx`](../apps/web/src/app/graph-rag/page.tsx).
- **Standalone GitHub repo (export):** [`docs/MKGRAG_STANDALONE_REPO.md`](MKGRAG_STANDALONE_REPO.md) — template under `tools/mkgrag-standalone-repo/` plus `scripts/sync-mkgrag-standalone-template.sh` and `scripts/export-mkgrag-github-repo.sh`.
- **ArcadeDB:** [ArcadeDB documentation](https://docs.arcadedb.com/) — HTTP API `POST /api/v1/command/{database}`, `POST /api/v1/server`.

## Configuration

| Env | Purpose |
|-----|---------|
| `MKGRAG_BACKEND` | `memory` (default) or `arcadedb` |
| `ARCADEDB_HTTP_URL` | e.g. `http://arcadedb:2480` in Compose or `http://localhost:2480` on host |
| `ARCADEDB_USER` / `ARCADEDB_PASSWORD` / `ARCADEDB_DATABASE` | HTTP basic + database name (default `mkgrag`) |
| `MKGRAG_AUTO_SEED_MEMORY` | Load synthetic corpus on first use (memory) |
| `MKGRAG_AUTO_SEED_ARCADE` | Insert synthetic vertices when Arcade has no chunks |
| `MKGRAG_DEFAULT_DATASET` | `small` \| `medium` \| `large` filter on seeded data |

Compose: `docker compose --profile mkgrag up -d arcadedb` (root password in compose: `mkgraglocal`). For ingest ASR, also start **`--profile whisper`** when needed.

## Data model (summary)

- **Vertices:** `Video`, `Channel`, `TranscriptChunk` (with `embedding` float list), `Entity`.
- **Logical edges:** `FROM_CHANNEL`, `HAS_CHUNK`, `MENTIONS` (memory subgraph; Arcade seed stores `mention_entities` on chunks for small demos).
- **Stable IDs:** `chunk_id` = SHA-1 hex of `video_id:start_ms:end_ms` (see `mkgrag_rag.ids.make_chunk_id`).

## Legal / CI

- **Repository text** is **synthetic** only (superhero-shaped fixtures). Do not commit real studio transcripts.
- **CI** uses the **synthetic** corpus; large real YouTube corpora are **local/operator** only.
- **Performance benchmarks** are **manual** — see `tools/mkgrag-perf/search_bench.py` (not a PR gate).

## Tests

- **Python unit:** `packages/mkgrag-rag/tests`, `services/api/tests/test_graph_rag_routes.py`.
- **Integration:** `tests/integration/test_mkgrag_http.py` with `COMPOSE_INTEGRATION=1`.
- **Optional Arcade probe:** `pytest -m mkgrag_arcade` with `ARCADEDB_HTTP_URL` set.
- **Playwright:** `apps/web/e2e/journeys/uj-studio-broll-superhero.spec.ts`.
