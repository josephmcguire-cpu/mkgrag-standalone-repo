"""Vector similarity and graph fusion (pure functions, easy to unit test)."""

from __future__ import annotations

import math

from mkgrag_rag.embedding_prepare import chunk_embedding_vector
from mkgrag_rag.models import GraphRagSearchRequest
from mkgrag_rag.state import GraphRagState


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity in [-1, 1]; empty or mismatched lengths → 0.0."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        na += x * x
        nb += y * y
    denom = math.sqrt(na) * math.sqrt(nb)
    return dot / denom if denom else 0.0


def vector_distance_from_similarity(sim: float) -> float:
    """Map cosine similarity to a distance-like score (lower is better)."""
    return max(0.0, 1.0 - sim)


def graph_boost_for_chunk(
    chunk_id: str,
    *,
    top_chunk_id: str | None,
    entity_filters: set[str],
    state: GraphRagState,
) -> float:
    """Heuristic boost from entity filters and overlap with the top hit."""
    boost = 0.0
    ents = state.chunk_entities.get(chunk_id, set())
    if entity_filters and ents & entity_filters:
        boost += 0.12
    if top_chunk_id and chunk_id != top_chunk_id:
        top_ents = state.chunk_entities.get(top_chunk_id, set())
        if top_ents & ents:
            boost += 0.06
    return boost


def fused_score(vector_sim: float, graph_boost: float) -> float:
    """Combine dense retrieval score with graph boost (higher is better)."""
    return vector_sim + graph_boost


def text_snippet(text: str, max_len: int = 220) -> str:
    """Single-line excerpt for API responses."""
    one = " ".join(text.split())
    if len(one) <= max_len:
        return one
    return one[: max_len - 1].rstrip() + "…"


def rank_chunks_for_query(
    query_embedding: list[float],
    request: GraphRagSearchRequest,
    state: GraphRagState,
) -> list[tuple[str, float, float, float]]:
    """Return sorted (chunk_id, fused, vector_sim, graph_boost) descending by fused.

    Skips chunks without embeddings or wrong dataset.
    """
    filters = set(request.entity_filters)
    candidates: list[tuple[str, float]] = []
    mode = request.embedding_mode
    for cid, chunk in state.chunks.items():
        if chunk.dataset != request.dataset:
            continue
        emb = chunk_embedding_vector(chunk, mode)
        if not emb:
            continue
        sim = cosine_similarity(query_embedding, emb)
        candidates.append((cid, sim))

    if not candidates:
        return []

    candidates.sort(key=lambda t: t[1], reverse=True)
    top_id = candidates[0][0]

    rescored: list[tuple[str, float, float, float]] = []
    for cid, sim in candidates:
        gb = graph_boost_for_chunk(cid, top_chunk_id=top_id, entity_filters=filters, state=state)
        fs = fused_score(sim, gb)
        rescored.append((cid, fs, sim, gb))
    rescored.sort(key=lambda t: t[1], reverse=True)
    return rescored[: request.top_k]


def collect_hits_from_ranked(
    ranked: list[tuple[str, float, float, float]],
    state: GraphRagState,
) -> list:
    """Build SegmentHit models from rank tuples."""
    from mkgrag_rag.models import SegmentHit

    out: list[SegmentHit] = []
    for cid, fused, sim, gb in ranked:
        ch = state.chunks.get(cid)
        if ch is None:
            continue
        v = state.videos.get(ch.video_id)
        out.append(
            SegmentHit(
                chunk_id=cid,
                video_id=ch.video_id,
                start_sec=ch.start_sec,
                end_sec=ch.end_sec,
                text_snippet=text_snippet(ch.text),
                score=fused,
                vector_distance=vector_distance_from_similarity(sim),
                graph_boost=gb,
                webpage_url=v.webpage_url if v else "",
            )
        )
    return out
