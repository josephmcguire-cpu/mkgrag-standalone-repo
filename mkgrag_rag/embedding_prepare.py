"""Build per-mode embedding text and fill :attr:`TranscriptChunkRecord.embeddings` on demand."""

from __future__ import annotations

import time
from collections.abc import Callable

from mkgrag_rag.models import DatasetName, EmbeddingMode, GraphRagSearchRequest, TranscriptChunkRecord
from mkgrag_rag.state import GraphRagState

EMBEDDING_MODE_TRANSCRIPT: EmbeddingMode = "transcript"
EMBEDDING_MODE_METADATA: EmbeddingMode = "metadata"
EMBEDDING_MODE_FULL: EmbeddingMode = "full"


def metadata_text_for_chunk(chunk: TranscriptChunkRecord, state: GraphRagState) -> str:
    """Concatenate video title, description, URL, and channel label for metadata-only retrieval."""
    v = state.videos.get(chunk.video_id)
    parts: list[str] = []
    if v:
        if v.title:
            parts.append(v.title)
        if v.description:
            parts.append(v.description)
        if v.webpage_url:
            parts.append(v.webpage_url)
        if v.channel_id:
            ch = state.channels.get(v.channel_id)
            parts.append(ch.title if ch and ch.title else v.channel_id)
    return " ".join(parts).strip()


def text_for_embedding_mode(chunk: TranscriptChunkRecord, state: GraphRagState, mode: EmbeddingMode) -> str:
    """Plain text fed into the embedder for this chunk and mode."""
    if mode == EMBEDDING_MODE_TRANSCRIPT:
        return chunk.text.strip() or " "
    if mode == EMBEDDING_MODE_METADATA:
        meta = metadata_text_for_chunk(chunk, state)
        return meta if meta else (chunk.text.strip() or " ")
    if mode == EMBEDDING_MODE_FULL:
        meta = metadata_text_for_chunk(chunk, state)
        tx = chunk.text.strip()
        if meta and tx:
            return f"{meta}\n{tx}"
        return (meta or tx or " ").strip() or " "
    return chunk.text.strip() or " "


def chunk_embedding_vector(chunk: TranscriptChunkRecord, mode: EmbeddingMode) -> list[float] | None:
    """Return the stored vector for ``mode``, falling back to legacy :attr:`embedding` for transcript."""
    vec = chunk.embeddings.get(mode)
    if vec:
        return vec
    if mode == EMBEDDING_MODE_TRANSCRIPT and chunk.embedding:
        return chunk.embedding
    return None


def ensure_embeddings_for_state(
    state: GraphRagState,
    request: GraphRagSearchRequest,
    embed_texts: Callable[[list[str]], list[list[float]]],
    *,
    model_id: str,
    batch_size: int = 32,
) -> tuple[int, float]:
    """Compute and store missing ``request.embedding_mode`` vectors for chunks in ``request.dataset``.

    Returns ``(chunks_updated, elapsed_seconds)``.
    """
    mode = request.embedding_mode
    ds: DatasetName = request.dataset
    need: list[tuple[str, str]] = []
    for cid, ch in state.chunks.items():
        if ch.dataset != ds:
            continue
        if chunk_embedding_vector(ch, mode) is not None:
            continue
        text = text_for_embedding_mode(ch, state, mode)
        need.append((cid, text))

    if not need:
        return 0, 0.0

    t0 = time.perf_counter()
    updated = 0
    for i in range(0, len(need), batch_size):
        batch = need[i : i + batch_size]
        cids = [c for c, _ in batch]
        texts = [t for _, t in batch]
        vectors = embed_texts(texts)
        if len(vectors) != len(cids):
            break
        for cid, vec in zip(cids, vectors, strict=True):
            ch = state.chunks.get(cid)
            if ch is None:
                continue
            ch.embeddings[mode] = vec
            if mode == EMBEDDING_MODE_TRANSCRIPT:
                ch.embedding = vec
            if model_id and not (ch.embedding_model_id or "").strip():
                ch.embedding_model_id = model_id
            updated += 1
    return updated, time.perf_counter() - t0
