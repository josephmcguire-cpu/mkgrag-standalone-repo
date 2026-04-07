"""ASGI entrypoint for the standalone MKGRAG API."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from mkgrag_api.routes import router as graph_rag_router
from mkgrag_api.settings import get_settings

log = logging.getLogger(__name__)

app = FastAPI(
    title="MKGRAG API",
    version="0.1.0",
    description=(
        "Standalone graph RAG API over **transcript chunks** (Video, TranscriptChunk, Entity, Channel). "
        "Backends: in-memory (**memory**) or **Neo4j** over Bolt (`MKGRAG_BACKEND`, `NEO4J_URI`). "
        "Features: hybrid-ish ranking, optional **embedding modes** (transcript / metadata / full), "
        "optional **Ollama** blurbs on search, and **`GET /graph-rag/health`** with Ollama + Whisper probes. "
        "Liveness: **`GET /health`** (plain JSON) for load balancers and Docker healthchecks."
    ),
)


def _configure_cors(application: FastAPI) -> None:
    settings = get_settings()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


_configure_cors(app)
app.include_router(graph_rag_router)


@app.get(
    "/health",
    summary="Liveness",
    description="Minimal probe for orchestration; use `/graph-rag/health` for full status.",
)
def root_health() -> dict[str, str]:
    return {"status": "ok", "service": "mkgrag-api"}


def run() -> None:
    import uvicorn

    uvicorn.run("mkgrag_api.main:app", host="0.0.0.0", port=8088, reload=False)


if __name__ == "__main__":  # pragma: no cover
    run()
