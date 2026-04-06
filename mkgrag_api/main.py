"""ASGI entrypoint for the standalone MKGRAG API."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from mkgrag_api.routes import router as graph_rag_router
from mkgrag_api.settings import get_settings

log = logging.getLogger(__name__)

app = FastAPI(title="MKGRAG API", version="0.1.0", description="Graph RAG + transcript segments (standalone service)")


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


@app.get("/health")
def root_health() -> dict[str, str]:
    return {"status": "ok", "service": "mkgrag-api"}


def run() -> None:
    import uvicorn

    uvicorn.run("mkgrag_api.main:app", host="0.0.0.0", port=8088, reload=False)


if __name__ == "__main__":
    run()
