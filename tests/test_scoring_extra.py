"""Edge cases for ranking and hit collection."""

from __future__ import annotations

import pytest

from mkgrag_rag.models import GraphRagSearchRequest, TranscriptChunkRecord
from mkgrag_rag.scoring import collect_hits_from_ranked, cosine_similarity, rank_chunks_for_query, text_snippet
from mkgrag_rag.state import GraphRagState


@pytest.mark.unit
def test_cosine_empty() -> None:
    assert cosine_similarity([], [1.0]) == 0.0
    assert cosine_similarity([1.0], [1.0, 2.0]) == 0.0


@pytest.mark.unit
def test_rank_skips_missing_embedding() -> None:
    st = GraphRagState()
    st.chunks["a"] = TranscriptChunkRecord(
        chunk_id="a",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t",
        embedding=None,
    )
    req = GraphRagSearchRequest(query="q", dataset="small")
    assert rank_chunks_for_query([1.0, 0.0], req, st) == []


@pytest.mark.unit
def test_collect_hits_skips_stale_id() -> None:
    st = GraphRagState()
    hits = collect_hits_from_ranked([("missing", 1.0, 0.9, 0.0)], st)
    assert hits == []


@pytest.mark.unit
def test_text_snippet_short() -> None:
    assert text_snippet("hi", max_len=10) == "hi"
