"""Per-mode embedding text and on-demand vector fill."""

from __future__ import annotations

from typing import Any, cast

import pytest

from mkgrag_rag.embedding_prepare import (
    chunk_embedding_vector,
    ensure_embeddings_for_state,
    metadata_text_for_chunk,
    text_for_embedding_mode,
)
from mkgrag_rag.models import ChannelRecord, GraphRagSearchRequest, TranscriptChunkRecord, VideoRecord
from mkgrag_rag.seed import stable_fake_embedding
from mkgrag_rag.state import GraphRagState


@pytest.mark.unit
def test_metadata_text_combines_video_fields() -> None:
    st = GraphRagState()
    st.channels["ch1"] = ChannelRecord(channel_id="ch1", title="Channel One")
    st.videos["v1"] = VideoRecord(
        video_id="v1",
        title="Cool Trailer",
        description="Explosions",
        channel_id="ch1",
        webpage_url="https://ex.invalid/v1",
    )
    ch = TranscriptChunkRecord(
        chunk_id="c1" * 4,
        video_id="v1",
        start_sec=0,
        end_sec=1,
        text="spoken words",
        embedding=[0.1],
        embeddings={},
    )
    meta = metadata_text_for_chunk(ch, st)
    assert "Cool Trailer" in meta and "Explosions" in meta and "Channel One" in meta


@pytest.mark.unit
def test_chunk_embedding_vector_legacy_transcript() -> None:
    v = [0.2]
    ch = TranscriptChunkRecord(
        chunk_id="x" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t",
        embedding=v,
        embeddings={},
    )
    assert chunk_embedding_vector(ch, "transcript") == v


@pytest.mark.unit
def test_ensure_embeddings_populates_metadata_mode() -> None:
    st = GraphRagState()
    st.channels["ch"] = ChannelRecord(channel_id="ch", title="Ch")
    st.videos["vid"] = VideoRecord(video_id="vid", title="Title Only", channel_id="ch")
    vec_t = stable_fake_embedding("transcript", 8)
    ch = TranscriptChunkRecord(
        chunk_id="abc12345",
        video_id="vid",
        start_sec=0,
        end_sec=1,
        text="hello",
        embedding=vec_t,
        embeddings={"transcript": vec_t},
    )
    st.chunks[ch.chunk_id] = ch
    req = GraphRagSearchRequest(query="q", dataset="small", embedding_mode="metadata")

    def embed_texts(texts: list[str]) -> list[list[float]]:
        return [stable_fake_embedding(t, 8) for t in texts]

    n, sec = ensure_embeddings_for_state(st, req, embed_texts, model_id="test-model")
    assert n == 1
    assert sec >= 0
    assert chunk_embedding_vector(ch, "metadata") is not None
    assert len(chunk_embedding_vector(ch, "metadata") or []) == 8


@pytest.mark.unit
def test_text_for_embedding_modes() -> None:
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="T", description="D")
    ch = TranscriptChunkRecord(
        chunk_id="a" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="body",
        embedding=None,
        embeddings={},
    )
    assert "body" in text_for_embedding_mode(ch, st, "transcript")
    assert "T" in text_for_embedding_mode(ch, st, "metadata")
    assert "T" in text_for_embedding_mode(ch, st, "full") and "body" in text_for_embedding_mode(ch, st, "full")


@pytest.mark.unit
def test_text_for_embedding_full_meta_only_or_fallback_space() -> None:
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="OnlyTitle", description="")
    ch_meta = TranscriptChunkRecord(
        chunk_id="b" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="   ",
        embedding=None,
        embeddings={},
    )
    assert text_for_embedding_mode(ch_meta, st, "full") == "OnlyTitle"
    st2 = GraphRagState()
    st2.videos["v2"] = VideoRecord(video_id="v2", title="", description="")
    ch_empty = TranscriptChunkRecord(
        chunk_id="c" * 8,
        video_id="v2",
        start_sec=0,
        end_sec=1,
        text="",
        embedding=None,
        embeddings={},
    )
    assert text_for_embedding_mode(ch_empty, st2, "full") == " "


@pytest.mark.unit
def test_ensure_embeddings_stops_on_batch_length_mismatch() -> None:
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="T")
    ch = TranscriptChunkRecord(
        chunk_id="d" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="need vec",
        embedding=None,
        embeddings={},
    )
    st.chunks[ch.chunk_id] = ch
    req = GraphRagSearchRequest(query="q", dataset="small", embedding_mode="transcript")

    def bad_embed(_texts: list[str]) -> list[list[float]]:
        return []

    n, _ = ensure_embeddings_for_state(st, req, bad_embed, model_id="m")
    assert n == 0
    assert chunk_embedding_vector(ch, "transcript") is None


@pytest.mark.unit
def test_ensure_embeddings_transcript_sets_legacy_embedding_field() -> None:
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="T")
    ch = TranscriptChunkRecord(
        chunk_id="e" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="embed me",
        embedding=None,
        embeddings={},
    )
    st.chunks[ch.chunk_id] = ch
    req = GraphRagSearchRequest(query="q", dataset="small", embedding_mode="transcript")

    def embed_texts(texts: list[str]) -> list[list[float]]:
        return [stable_fake_embedding(t, 8) for t in texts]

    n, _ = ensure_embeddings_for_state(st, req, embed_texts, model_id="mid")
    assert n == 1
    assert ch.embedding is not None
    assert ch.embedding_model_id == "mid"


@pytest.mark.unit
def test_ensure_embeddings_skips_removed_chunk_mid_batch() -> None:
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="T")
    ch = TranscriptChunkRecord(
        chunk_id="f" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="x",
        embedding=None,
        embeddings={},
    )
    st.chunks[ch.chunk_id] = ch
    req = GraphRagSearchRequest(query="q", dataset="small", embedding_mode="transcript")
    seen: list[str] = []

    def embed_texts(texts: list[str]) -> list[list[float]]:
        seen.extend(texts)
        del st.chunks[ch.chunk_id]
        return [stable_fake_embedding(t, 8) for t in texts]

    n, _ = ensure_embeddings_for_state(st, req, embed_texts, model_id="")
    assert n == 0


@pytest.mark.unit
def test_text_for_embedding_unknown_mode_falls_back_to_transcript_text() -> None:
    st = GraphRagState()
    ch = TranscriptChunkRecord(
        chunk_id="g" * 8,
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="  body  ",
        embedding=None,
        embeddings={},
    )
    out = text_for_embedding_mode(ch, st, cast(Any, "unknown-mode"))
    assert out == "body"
