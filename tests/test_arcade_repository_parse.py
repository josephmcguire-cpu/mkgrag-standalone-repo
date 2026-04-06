"""Arcade row hydration (no live DB)."""

from __future__ import annotations

import pytest

from mkgrag_rag.arcade_repository import _state_from_arcade_rows


@pytest.mark.unit
def test_state_from_arcade_rows_builds_chunk_and_entity() -> None:
    st = _state_from_arcade_rows(
        [
            {
                "chunk_id": "c1",
                "video_id": "v1",
                "start_sec": 0.0,
                "end_sec": 1.0,
                "text": "hello",
                "embedding": [0.2, 0.4],
                "mention_entities": ["e1"],
            }
        ],
        [{"video_id": "v1", "title": "Vid", "dataset": "small", "channel_id": "ch1", "duration_sec": 10.0}],
        [{"entity_id": "e1", "kind": "person", "canonical_name": "Pat"}],
        "small",
    )
    assert st.chunks["c1"].text == "hello"
    assert "e1" in st.chunk_entities["c1"]
    assert st.entities["e1"].canonical_name == "Pat"
    assert "ch1" in st.channels
