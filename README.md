# MKGRAG standalone (Graph RAG API)

FastAPI service: `POST /graph-rag/search`, `GET /graph-rag/subgraph`, and related routes, plus the **`mkgrag_rag`** library (in-memory or ArcadeDB, synthetic B-roll seed).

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

- http://127.0.0.1:8088/docs  
- http://127.0.0.1:8088/graph-rag/health  

## Docker

```bash
docker compose up --build
```

Optional ArcadeDB: `docker compose --profile mkgrag up -d` and set `MKGRAG_BACKEND=arcadedb`, `ARCADEDB_HTTP_URL=http://arcadedb:2480` on the API service.

## Web UI

Copy the monorepo Next.js route `apps/web/src/app/graph-rag` and `GraphRagExplorer.tsx`; set **`NEXT_PUBLIC_API_URL`** to this API (e.g. `http://127.0.0.1:8088`).

## License

Apache-2.0 (see `LICENSE` in exported repos; the export script copies it from the monorepo).
