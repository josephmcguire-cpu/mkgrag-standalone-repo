"""Chunk id determinism and Pydantic validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mkgrag_rag.ids import make_chunk_id
from mkgrag_rag.models import GraphRagSearchRequest, TranscriptChunkRecord


@pytest.mark.unit
def test_make_chunk_id_stable() -> None:
    a = make_chunk_id("vid1", 0, 5000)
    b = make_chunk_id("vid1", 0, 5000)
    c = make_chunk_id("vid1", 1, 5000)
    assert a == b
    assert a != c
    assert len(a) == 40


@pytest.mark.unit
def test_transcript_chunk_validation() -> None:
    ch = TranscriptChunkRecord(
        chunk_id="abc",
        video_id="v",
        start_sec=0.0,
        end_sec=1.0,
        text="hello",
        embedding=[0.1, 0.2],
    )
    assert ch.dataset == "small"


@pytest.mark.unit
def test_search_request_top_k_bounds() -> None:
    with pytest.raises(ValidationError):
        GraphRagSearchRequest(query="x", top_k=0)
