# Neo4j Bolt + Cypher for MKGRAG

The FastAPI service uses the **Python Neo4j driver** over Bolt when `MKGRAG_BACKEND=neo4j` (`NEO4J_URI`, …). The Next.js app uses the **Neo4j JavaScript driver** over Bolt for optional graph exploration—typically the same database (default **`neo4j`**).

## Compose

Profile `mkgrag` starts **neo4j:5-community** with HTTP **17474→7474** and Bolt **17687→7687** on the host (container ports stay 7474/7687). **Default `NEO4J_AUTH` is `none`** (no native DB authentication on a **new** data volume). Set **`NEO4J_BOLT_AUTH_DISABLED=1`** in the repo `.env`, API env, and `web/.env.local` so Python and Next.js Bolt clients omit credentials. For password auth instead, set `NEO4J_AUTH=neo4j/mkgraglocal` when starting compose, use a matching `NEO4J_PASSWORD`, and **unset** / set `NEO4J_BOLT_AUTH_DISABLED=0`. Override published ports with `MKGRAG_NEO4J_HTTP_PORT` / `MKGRAG_NEO4J_BOLT_PORT`.

### Data persistence (Docker)

The Neo4j service mounts a **Docker named volume** (`mkgrag_neo4j` in `docker-compose.yml`, driver `local`) at **`/data`**. That store **persists** across container stops, image updates, and **`docker compose down`** (without `-v`). To **delete** the database, remove the volume explicitly, e.g. **`docker compose --profile mkgrag down -v`** or **`docker volume rm`** on the project-prefixed volume name (see `docker volume ls`). The compose file top-level **`name: mkgrag`** affects the default volume name prefix on the host.

### Password authentication (optional)

The stack **defaults** to no native Neo4j auth (`NEO4J_AUTH=none` in compose). To use **`neo4j` / `mkgraglocal`** (or another user/password), set `NEO4J_AUTH` accordingly when starting compose, put the password in `NEO4J_PASSWORD`, and set **`NEO4J_BOLT_AUTH_DISABLED=0`**. This only applies on a **new** `/data` volume; an existing volume keeps its stored credentials until you remove the volume (see Neo4j Operations Manual — Docker).

**Client alignment:** when the server has auth disabled, **`NEO4J_BOLT_AUTH_DISABLED=1`** in the repo root `.env`, API container env, and `web/.env.local` makes the Python driver call `GraphDatabase.driver(uri)` without `auth=` and the JS driver call `neo4j.driver(uri)` with one argument. **Do not use auth-disabled mode in production or on untrusted networks.**

## Web app (server-only env)

Use `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` (see `web/.env.example`). Do not expose passwords via `NEXT_PUBLIC_*`.

**Credential drift:** the API reads the repo root `.env`; Next.js only loads files under `web/`. Running **`make dev-setup`** or **`make dev`** runs `scripts/sync_neo4j_env_web.py`, which **upserts** `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`, and `NEO4J_BOLT_AUTH_DISABLED` from `.env` into `web/.env.local` so Bolt routes match the API.

**Full-graph view (UI):** `POST /api/graph/bolt-full-graph` with JSON `{ "dataset": "small"|…, "limitPerLabel"?: number }` loads capped `Video` / `TranscriptChunk` rows for that dataset, resolves `mention_entities` into `Entity` nodes and `channel_id` into `Channel` nodes, and returns a `GraphSubgraph` with logical edges `HAS_CHUNK`, `FROM_CHANNEL`, and `MENTIONS` (same shape as the in-memory ego graph). Default cap is 2000 per label (max 10000).

## Vertex labels and properties

These match `mkgrag_rag/neo4j_repository.py` `MERGE` / `SET` fields:

| Label | Key properties |
|-------|----------------|
| `Channel` | `channel_id`, `title` |
| `Video` | `video_id`, `title`, `description`, `channel_id`, `duration_sec`, `dataset`, `webpage_url` |
| `TranscriptChunk` | `chunk_id`, `video_id`, `start_sec`, `end_sec`, `text`, `dataset`, `embedding`, `embedding_model_id`, `mention_entities` |
| `Entity` | `entity_id`, `kind`, `canonical_name` |

**Note:** The demo seed does **not** create explicit `HAS_CHUNK` / `MENTIONS` relationships; chunk→video is via `TranscriptChunk.video_id`, and chunk→entities via `mention_entities` on the chunk node. Cypher for the UI should follow that shape (see Route Handlers under `web/app/api/graph/`).

## Uniqueness constraints (recommended)

MKGRAG defines **business-key uniqueness** so `MERGE` anchors stay stable and accidental duplicates are rejected:

- `Channel.channel_id`
- `Video.video_id`
- `TranscriptChunk.chunk_id`
- `Entity.entity_id`

The helper `apply_neo4j_schema_constraints(driver, database=...)` in `mkgrag_rag/neo4j_repository.py` runs idempotent `CREATE CONSTRAINT … IF NOT EXISTS` statements (Neo4j 5+). **`mkgrag-seed-neo4j`** invokes it best-effort before `seed` / `add` (failures are ignored so older servers still work).

## Python driver usage

`Neo4jGraphRagRepository` uses **`Session.execute_read`** for hydration queries and **`Session.execute_write`** for seeding and catalog upserts so work runs in managed read/write transactions (retries on transient errors, correct cluster routing). Bulk synthetic deletes use the same write-transaction pattern.

## Tips

1. Prefer **business keys** (`chunk_id`, `video_id`, `entity_id`) in `RETURN` rather than internal element ids.
2. The Python API hydrates into memory and runs ranking there; Bolt is the source of truth for persisted graphs.

## Automated tests (no live DB required)

- **Python:** `Neo4jGraphRagRepository` is covered with in-process fakes (`tests/test_neo4j_repository_mocked.py`). The factory branch for `MKGRAG_BACKEND=neo4j` is covered in `tests/test_factory.py` and `tests/test_mkgrag_api_state.py` (Bolt driver mocked).
- **Next.js:** Bolt route handlers (`web/app/api/graph/bolt-*.ts`) are covered by Vitest with `neo4j-driver` mocked; env vars use the `NEO4J_*` names from `web/.env.example`.

Running a real Neo4j container is optional for developers; CI does not start Neo4j.
