"""Fusion and cosine helpers."""

from __future__ import annotations

import pytest

from mkgrag_rag.models import GraphRagSearchRequest, TranscriptChunkRecord, VideoRecord
from mkgrag_rag.scoring import (
    cosine_similarity,
    fused_score,
    graph_boost_for_chunk,
    rank_chunks_for_query,
    text_snippet,
    vector_distance_from_similarity,
)
from mkgrag_rag.state import GraphRagState


@pytest.mark.unit
def test_cosine_orthogonal() -> None:
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


@pytest.mark.unit
def test_cosine_parallel() -> None:
    assert cosine_similarity([1.0, 0.0], [2.0, 0.0]) == pytest.approx(1.0)


@pytest.mark.unit
def test_vector_distance_from_similarity() -> None:
    assert vector_distance_from_similarity(1.0) == 0.0
    assert vector_distance_from_similarity(0.0) == 1.0


@pytest.mark.unit
def test_fused_score() -> None:
    assert fused_score(0.8, 0.1) == pytest.approx(0.9)


@pytest.mark.unit
def test_text_snippet_truncates() -> None:
    long = "word " * 100
    s = text_snippet(long, max_len=30)
    assert len(s) <= 31
    assert s.endswith("…")


@pytest.mark.unit
def test_graph_boost_entity_filter() -> None:
    st = GraphRagState()
    st.chunk_entities["c1"] = {"e1"}
    st.chunk_entities["c2"] = set()
    b = graph_boost_for_chunk("c1", top_chunk_id="c2", entity_filters={"e1"}, state=st)
    assert b > 0


@pytest.mark.unit
def test_rank_chunks_for_query_orders_by_fusion() -> None:
    st = GraphRagState()
    st.chunks["a"] = TranscriptChunkRecord(
        chunk_id="a",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="alpha",
        embedding=[1.0, 0.0, 0.0],
    )
    st.chunks["b"] = TranscriptChunkRecord(
        chunk_id="b",
        video_id="v",
        start_sec=1,
        end_sec=2,
        text="beta",
        embedding=[0.0, 1.0, 0.0],
    )
    st.videos["v"] = VideoRecord(video_id="v", title="T", dataset="small")
    st.chunk_entities["a"] = {"e1"}
    st.chunk_entities["b"] = {"e2"}
    st.video_chunks["v"] = ["a", "b"]
    req = GraphRagSearchRequest(query="q", top_k=2, dataset="small", entity_filters=["e1"])
    qe = [1.0, 0.0, 0.0]
    ranked = rank_chunks_for_query(qe, req, st)
    assert ranked[0][0] == "a"
