"""Graph RAG HTTP routes for the standalone MKGRAG service.

Endpoints mirror the historical MAM ``/graph-rag/*`` shape but are owned by this repo
(see ``mkgrag_api.main`` and ``mkgrag_rag``).
"""

from __future__ import annotations

import asyncio
import logging
from typing import cast

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from mkgrag_api import embeddings as _embeddings
from mkgrag_api.graph_rag_health import GraphRagHealthBundle, build_graph_rag_health
from mkgrag_api.settings import get_settings
from mkgrag_api.state import get_graph_rag_repo, set_graph_rag_repo
from mkgrag_rag.memory_repository import GraphRagRepository, MemoryGraphRagRepository
from mkgrag_rag.models import DatasetName, GraphRagSearchRequest, GraphRagSearchResponse
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository

log = logging.getLogger(__name__)

router = APIRouter(prefix="/graph-rag", tags=["graph-rag"])


def graph_rag_repo_dep() -> GraphRagRepository:
    return get_graph_rag_repo()


async def _optional_llm_answer(query: str, hit_texts: list[str]) -> str | None:
    settings = get_settings()
    base = (settings.ollama_base_url or "").strip().rstrip("/")
    if not base or not hit_texts:
        return None
    model = (settings.ollama_model or "").strip() or "tinyllama"
    ctx = "\n".join(f"- {t[:400]}" for t in hit_texts[:6])
    prompt = (
        "You are assisting a trailer editor. In 2-3 sentences, explain why these transcript "
        f"snippets relate to the search query.\nQuery: {query}\nSnippets:\n{ctx}"
    )
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 256, "num_ctx": min(settings.ollama_chat_num_ctx, 4096)},
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(f"{base}/api/chat", json=payload)
            r.raise_for_status()
            data = r.json()
            msg = data.get("message") or {}
            content = msg.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
    except Exception as e:  # pragma: no cover - network
        log.debug("mkgrag llm answer skipped: %s", e)
    return None


@router.post(
    "/search",
    response_model=GraphRagSearchResponse,
    summary="Search ranked transcript chunks",
    description=(
        "Computes the query embedding, optionally fills missing vectors for ``embedding_mode`` "
        "(synchronous; see ``chunks_embedded`` / ``embedding_prepare_seconds``), then ranks chunks "
        "for ``dataset``. Set ``include_llm_answer`` for a short Ollama summary (server needs "
        "``OLLAMA_BASE_URL``). Graph neighborhoods are served via Neo4j Bolt from the web app."
    ),
    responses={
        400: {
            "description": "Malformed JSON or unreadable request body",
        },
    },
)
async def graph_rag_search(
    body: GraphRagSearchRequest,
    repo: GraphRagRepository = Depends(graph_rag_repo_dep),
) -> GraphRagSearchResponse:
    settings = get_settings()
    model_id = (settings.embedding_model_id or "").strip()

    def embed_batch(texts: list[str]) -> list[list[float]]:
        return _embeddings.embed_texts(texts, settings)

    updated, prep_sec = await asyncio.to_thread(
        repo.ensure_search_embeddings,
        body,
        embed_batch,
        **{"model_id": model_id},
    )
    query_embedding = await asyncio.to_thread(_embeddings.embed_query, body.query, settings)
    resp = await asyncio.to_thread(repo.search, body, query_embedding)
    meta = {
        "embedding_mode": body.embedding_mode,
        "embedding_prepare_seconds": prep_sec,
        "chunks_embedded": updated,
    }
    if body.include_llm_answer and resp.hits:
        texts = [h.text_snippet for h in resp.hits]
        ans = await _optional_llm_answer(body.query, texts)
        return resp.model_copy(update={**meta, "answer": ans})
    return resp.model_copy(update=meta)


@router.get(
    "/health",
    response_model=GraphRagHealthBundle,
    summary="Graph RAG + Ollama + Whisper health",
    description=(
        "Returns ``backend``, ``chunk_count``, ``dataset_default``, and nested **ollama** / **whisper** "
        "objects. Ollama is probed with ``GET {OLLAMA_BASE_URL}/api/tags`` when configured; Whisper with "
        "``GET {WHISPER_BASE_URL}{WHISPER_HEALTH_PATH}`` when configured. Unconfigured services report "
        "``configured: false`` without network calls."
    ),
)
async def graph_rag_health(
    repo: GraphRagRepository = Depends(graph_rag_repo_dep),
) -> GraphRagHealthBundle:
    return await build_graph_rag_health(repo, get_settings())


@router.post(
    "/seed-demo",
    summary="Reload superhero demo corpus (memory or Neo4j)",
    description=(
        "Loads the synthetic superhero fixture. With ``MKGRAG_BACKEND=memory``, replaces the process "
        "repository with an in-memory graph. With ``MKGRAG_BACKEND=neo4j``, writes the same corpus "
        "to the configured database via Bolt. Unsupported backends return 400. "
        "Query ``dataset`` must be **small**, **medium**, or **large** (invalid values map to **small**)."
    ),
    responses={
        400: {
            "description": "Backend does not support seed-demo, or bad request",
        },
    },
)
async def graph_rag_seed_demo(
    dataset: str = Query(
        "small",
        description="Demo corpus size: small | medium | large (not catalog).",
    ),
) -> dict[str, str | int]:
    settings = get_settings()
    backend = (settings.mkgrag_backend or "").lower().strip()
    ds = cast(DatasetName, dataset if dataset in ("small", "medium", "large") else "small")
    from mkgrag_rag.seed import load_superhero_synthetic_corpus

    if backend == "memory":
        fresh = MemoryGraphRagRepository()
        load_superhero_synthetic_corpus(fresh, dataset=ds, embedding_dim=settings.embedding_dim)
        set_graph_rag_repo(fresh)
        return {"status": "ok", "chunks": len(fresh.state.chunks), "dataset": ds}
    if backend == "neo4j":
        repo = get_graph_rag_repo()
        if not isinstance(repo, Neo4jGraphRagRepository):
            raise HTTPException(
                status_code=400,
                detail="seed-demo requires Neo4jGraphRagRepository when MKGRAG_BACKEND=neo4j",
            )
        fresh = MemoryGraphRagRepository()
        load_superhero_synthetic_corpus(fresh, dataset=ds, embedding_dim=settings.embedding_dim)
        repo.replace_state(fresh.state)
        await asyncio.to_thread(repo.write_memory_to_neo4j, ds)
        return {"status": "ok", "chunks": len(fresh.state.chunks), "dataset": ds}
    raise HTTPException(
        status_code=400,
        detail="seed-demo only supported for MKGRAG_BACKEND=memory or MKGRAG_BACKEND=neo4j",
    )
