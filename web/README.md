# MKGRAG web (Next.js)

Explorer UI for the standalone MKGRAG API: vector search against `POST /graph-rag/search` and **Neo4j Bolt** route handlers for graph text search, neighborhoods, and full-graph views.

## Setup

From the **repo root**:

```bash
cp web/.env.example web/.env.local
make web-install
make web-dev
```

Set:

- `NEXT_PUBLIC_MKGRAG_API_URL` — FastAPI base (e.g. `http://127.0.0.1:8088`).
- `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` — Bolt access for `/api/graph/bolt-neighborhood`, `/api/graph/bolt-search`, and `/api/graph/bolt-full-graph` (server-only; never use `NEXT_PUBLIC_*` for secrets).

With Docker Compose profile `mkgrag`, Neo4j is published on **17687** (Bolt) and **17474** (HTTP) on the host; use `bolt://127.0.0.1:17687` from the host (override with `MKGRAG_NEO4J_BOLT_PORT` / `MKGRAG_NEO4J_HTTP_PORT`).

From the repo root, **`make dev-setup`** or **`make dev`** refreshes `web/.env.local` from the root `.env` for the `NEO4J_*` keys so the Next.js Bolt routes use the same credentials as FastAPI.

## Scripts

| Command | Purpose |
|---------|---------|
| `npm run dev` | Next.js dev server (port 3000) |
| `npm run test` | Vitest unit tests |
| `npm run test:cov` | Vitest with coverage (CI uses this) |

## Docs

- Repo overview and API: [../README.md](../README.md)
- Neo4j schema / Cypher notes: [../docs/NEO4J_CYPHER.md](../docs/NEO4J_CYPHER.md)

This app was bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app); see the [Next.js documentation](https://nextjs.org/docs) for framework details.
