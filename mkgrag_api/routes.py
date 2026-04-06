"""Graph RAG HTTP routes (standalone; mirrors mam_api.graph_rag_routes)."""

from __future__ import annotations

import asyncio
import logging
from typing import cast

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from mkgrag_api import embeddings as _embeddings
from mkgrag_api.settings import get_settings
from mkgrag_api.state import get_graph_rag_repo, set_graph_rag_repo
from mkgrag_rag.memory_repository import GraphRagRepository
from mkgrag_rag.models import DatasetName, GraphRagSearchRequest, GraphRagSearchResponse, GraphSubgraph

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


@router.post("/search", response_model=GraphRagSearchResponse)
async def graph_rag_search(
    body: GraphRagSearchRequest,
    repo: GraphRagRepository = Depends(graph_rag_repo_dep),
) -> GraphRagSearchResponse:
    settings = get_settings()
    query_embedding = await asyncio.to_thread(_embeddings.embed_query, body.query, settings)
    resp = await asyncio.to_thread(repo.search, body, query_embedding)
    if body.include_llm_answer and resp.hits:
        texts = [h.text_snippet for h in resp.hits]
        ans = await _optional_llm_answer(body.query, texts)
        return resp.model_copy(update={"answer": ans})
    return resp


@router.get("/subgraph", response_model=GraphSubgraph)
async def graph_rag_subgraph(
    chunk_id: str = Query(..., min_length=8),
    hop_limit: int = Query(2, ge=0, le=4),
    repo: GraphRagRepository = Depends(graph_rag_repo_dep),
) -> GraphSubgraph:
    return await asyncio.to_thread(repo.subgraph_for_chunk, chunk_id, hop_limit)


@router.get("/health")
async def graph_rag_health(
    repo: GraphRagRepository = Depends(graph_rag_repo_dep),
) -> dict[str, str | int]:
    st = getattr(repo, "state", None)
    n = len(st.chunks) if st is not None else -1
    settings = get_settings()
    return {
        "backend": settings.mkgrag_backend,
        "chunk_count": n,
        "dataset_default": settings.mkgrag_default_dataset,
    }


@router.post("/seed-demo")
async def graph_rag_seed_demo(
    dataset: str = Query("small", description="small | medium | large"),
) -> dict[str, str | int]:
    settings = get_settings()
    if (settings.mkgrag_backend or "").lower().strip() != "memory":
        raise HTTPException(status_code=400, detail="seed-demo only supported for MKGRAG_BACKEND=memory")
    from mkgrag_rag.memory_repository import MemoryGraphRagRepository
    from mkgrag_rag.seed import load_superhero_synthetic_corpus

    ds = cast(DatasetName, dataset if dataset in ("small", "medium", "large") else "small")
    fresh = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(fresh, dataset=ds, embedding_dim=settings.embedding_dim)
    set_graph_rag_repo(fresh)
    return {"status": "ok", "chunks": len(fresh.state.chunks), "dataset": ds}
