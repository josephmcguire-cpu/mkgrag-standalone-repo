"""Integration: Whisper-style transcript ingest + entity enrichment + in-memory graph RAG.

``mkgrag_rag.ingest`` models ASR output as timed text segments; ``mkgrag_rag.enrich`` adds
entity links. These tests assert the two subsystems compose correctly through
:class:`~mkgrag_rag.memory_repository.MemoryGraphRagRepository` without HTTP.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from mkgrag_rag.enrich import apply_mentions_to_index, keyword_entity_guess, parse_entity_mentions_json
from mkgrag_rag.ingest import rough_transcript_segments, segments_to_chunks
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import ChannelRecord, EntityRecord, GraphRagSearchRequest, VideoRecord


def _deterministic_embed(text: str, *, dim: int = 8) -> list[float]:
    """Stable fake embedding so retrieval can target a known chunk without FastEmbed."""
    seed = text.encode("utf-8")
    out: list[float] = []
    while len(out) < dim:
        seed = hashlib.sha256(seed).digest()
        out.extend(float(b) / 255.0 for b in seed)
    return out[:dim]


@pytest.mark.integration
def test_whisper_style_segments_plus_keyword_enrichment_search_and_subgraph() -> None:
    catalog = [
        EntityRecord(
            entity_id="ent_captain_nova",
            kind="person",
            canonical_name="Captain Nova",
            aliases=["the captain"],
        ),
    ]
    transcript = "Captain Nova enters the hangar. The captain checks her readouts.\n\nLater, routine systems only."
    segments = rough_transcript_segments(transcript, duration_sec=90.0, max_chars=200)
    assert len(segments) >= 1

    video_id = "synthetic:asr:integration-1"
    chunks = segments_to_chunks(
        video_id,
        segments,
        dataset="catalog",
        embed_text=lambda t: _deterministic_embed(t),
        embedding_model_id="integration-test",
    )
    assert len(chunks) == len(segments)

    repo = MemoryGraphRagRepository()
    repo.upsert_channel(ChannelRecord(channel_id="ch1", title="Test Channel"))
    repo.upsert_video(
        VideoRecord(
            video_id=video_id,
            title="ASR integration clip",
            channel_id="ch1",
            duration_sec=90.0,
            dataset="catalog",
        ),
    )
    for ent in catalog:
        repo.upsert_entity(ent)
    for ch in chunks:
        repo.upsert_chunk(ch)
        for eid in keyword_entity_guess(ch.text, catalog):
            repo.add_mention(ch.chunk_id, eid)

    assert any(repo.state.chunk_entities.get(c.chunk_id) for c in chunks)

    query_vec = _deterministic_embed(chunks[0].text)
    req = GraphRagSearchRequest(
        query="ignored in test — embedding passed explicitly",
        top_k=4,
        dataset="catalog",
        embedding_mode="transcript",
    )
    resp = repo.search(req, query_vec)
    assert resp.hits, "expected at least one hit from matching transcript embedding"
    assert resp.hits[0].chunk_id == chunks[0].chunk_id
    sg = repo.subgraph_for_chunk(resp.hits[0].chunk_id, 2, dataset="catalog")
    labels = {e.get("label") for e in sg.edges}
    assert "HAS_CHUNK" in labels
    assert "MENTIONS" in labels


@pytest.mark.integration
def test_whisper_style_segments_plus_llm_json_mentions_applied_to_repository() -> None:
    segments = rough_transcript_segments("Alpha team reports ready. Bravo team standing by.", duration_sec=30.0)
    video_id = "synthetic:asr:integration-2"
    chunks = segments_to_chunks(
        video_id,
        segments,
        dataset="small",
        embed_text=lambda t: _deterministic_embed(t, dim=6),
        embedding_model_id="integration-test",
    )
    assert chunks

    repo = MemoryGraphRagRepository()
    repo.upsert_video(
        VideoRecord(video_id=video_id, title="Team comms", duration_sec=30.0, dataset="small"),
    )
    for ch in chunks:
        repo.upsert_chunk(ch)

    # Simulated LLM output: chunk_ids must match ingest-generated ids.
    payload = [
        {"chunk_id": chunks[0].chunk_id, "entity_id": "ent_alpha", "confidence": 0.95},
        {"chunk_id": chunks[-1].chunk_id, "entity_id": "ent_bravo", "confidence": 0.88},
    ]
    mentions = parse_entity_mentions_json(json.dumps(payload))
    apply_mentions_to_index(mentions, upsert_mention=repo.add_mention)

    for row in payload:
        assert row["entity_id"] in repo.state.chunk_entities.get(row["chunk_id"], set())

    # Entity rows are optional for mention sets; search still runs if embeddings exist.
    q = _deterministic_embed(chunks[0].text, dim=6)
    resp = repo.search(
        GraphRagSearchRequest(
            query="synthetic",
            dataset="small",
            top_k=2,
            entity_filters=["ent_alpha"],
            embedding_mode="transcript",
        ),
        q,
    )
    assert resp.hits
    assert any(h.chunk_id == chunks[0].chunk_id for h in resp.hits)
