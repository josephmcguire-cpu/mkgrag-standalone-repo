"""Tests for :func:`mkgrag_rag.ingest.rough_transcript_segments`."""

from __future__ import annotations

import pytest

from mkgrag_rag.ingest import rough_transcript_segments

pytestmark = pytest.mark.unit


def test_rough_transcript_segments_empty() -> None:
    assert rough_transcript_segments("", 60.0) == []
    assert rough_transcript_segments("   ", 60.0) == []


def test_rough_transcript_segments_single_block() -> None:
    segs = rough_transcript_segments("Hello world. Second sentence.", 10.0)
    assert len(segs) >= 1
    assert segs[0][0] == 0.0
    assert segs[-1][1] == 10.0
    joined = " ".join(t for _, _, t in segs)
    assert "Hello" in joined


def test_rough_transcript_segments_splits_paragraphs() -> None:
    a = " ".join(["Sentence alpha."] * 80)
    b = " ".join(["Sentence beta."] * 80)
    text = f"{a}\n\n{b}"
    segs = rough_transcript_segments(text, 100.0, max_chars=400)
    assert len(segs) >= 2
