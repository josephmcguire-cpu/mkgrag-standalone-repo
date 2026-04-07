# MKGRAG Python tests

Run from the **repository root** (not this directory):

```bash
uv sync --extra dev
uv run pytest tests -m "unit or api_schema" -q --cov=mkgrag_rag --cov=mkgrag_api --cov-fail-under=99
```

This matches [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## Markers

| Marker | Meaning |
|--------|---------|
| `unit` | Fast tests (default CI selection with `api_schema`) |
| `api_schema` | Schemathesis OpenAPI contract tests (`test_api_schemathesis.py`) |
| `integration` | Heavier pipelines (not in default CI selection) |
| `ollama_live` | Live Ollama HTTP (opt-in; `MKGRAG_LIVE_OLLAMA=1`) |
| `whisper_live` | Live Whisper health URL (opt-in; `MKGRAG_LIVE_WHISPER=1`) |
| `services_live` | Ollama + Whisper together (opt-in; `MKGRAG_LIVE_SERVICES=1`) |
| `neo4j_live` | Live Neo4j Bolt + factory + `/graph-rag/health` (opt-in; `MKGRAG_LIVE_NEO4J=1`; `NEO4J_BOLT_AUTH_DISABLED` must match server — `1` for `NEO4J_AUTH=none`, `0` + password for credentialed volumes) |
| `neo4j_live_no_auth` | Extra live checks when auth is off (opt-in; `MKGRAG_LIVE_NEO4J_NO_AUTH=1`; skips if server still requires credentials) |

### Live integration (local)

After `make dev-setup` (Whisper stub on :9000, `.env` URLs) and with Ollama running on :11434:

```bash
make test-integration
```

**Neo4j** (compose profile `mkgrag`; default published Bolt port **17687**):

```bash
docker compose --profile mkgrag up -d neo4j
make test-integration-neo4j
```

Or selectively:

```bash
export MKGRAG_LIVE_NEO4J=1
export NEO4J_URI=bolt://127.0.0.1:17687
uv run pytest tests/test_neo4j_live_integration.py -v -m neo4j_live
```

**Neo4j no-auth regression** (optional; same default as compose `NEO4J_AUTH=none`; see [docs/NEO4J_CYPHER.md](../docs/NEO4J_CYPHER.md)):

```bash
make test-integration-neo4j-no-auth
```

If Neo4j still requires a password (old volume), those tests **skip**. With anonymous Bolt allowed, they run and must pass.

```bash
export MKGRAG_LIVE_NEO4J_NO_AUTH=1
export NEO4J_URI=bolt://127.0.0.1:17687
uv run pytest tests/test_neo4j_live_no_auth_integration.py -v -m neo4j_live_no_auth
```

Or selectively (Ollama / Whisper only):

```bash
export MKGRAG_LIVE_WHISPER=1
uv run pytest tests/test_whisper_integration.py -v -m whisper_live
```

## Backends under test

- **Default route tests** use `MemoryGraphRagRepository` and `MKGRAG_BACKEND=memory` so CI stays hermetic.
- **Neo4j** persistence is covered with **mocks** (no container): `test_neo4j_repository_mocked.py`, `test_factory.py`, `test_mkgrag_api_state.py`, and neo4j branches in `test_mkgrag_api_routes.py` (e.g. `seed-demo`).
- **Graph hydration** from property maps: `test_graph_hydration.py`.
- **Bulk synthetic YouTube-shaped seed / delete**: `test_synthetic_youtube_bulk.py`.

Opt-in live Neo4j Bolt tests: `test_neo4j_live_integration.py` (`neo4j_live`) and `test_neo4j_live_no_auth_integration.py` (`neo4j_live_no_auth`); default CI still excludes them.

## Frontend

Next.js tests live under `web/` (`npm run test` / `npm run test:cov`).
