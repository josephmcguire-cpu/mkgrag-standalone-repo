"""Row hydration into GraphRagState (no live DB)."""

from __future__ import annotations

import pytest

from mkgrag_rag.graph_hydration import state_from_storage_rows


@pytest.mark.unit
def test_state_from_storage_rows_builds_chunk_and_entity() -> None:
    st = state_from_storage_rows(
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


@pytest.mark.unit
def test_state_from_storage_rows_skips_bad_chunk_rows_and_embedding() -> None:
    st = state_from_storage_rows(
        [
            {"chunk_id": "", "video_id": "v1"},
            {"chunk_id": "c2", "video_id": "v2", "embedding": ["nope"], "mention_entities": "x"},
        ],
        [{"video_id": "v2", "title": "V2", "dataset": "small"}],
        [],
        "small",
    )
    assert "c2" in st.chunks
    assert st.chunks["c2"].embedding is None
    assert st.chunk_entities["c2"] == set()


@pytest.mark.unit
def test_float_list_scalar_embedding_returns_none() -> None:
    st = state_from_storage_rows(
        [{"chunk_id": "h" * 8, "video_id": "v", "embedding": 3.14}],
        [],
        [],
        "small",
    )
    assert st.chunks["h" * 8].embedding is None


@pytest.mark.unit
def test_state_from_storage_rows_float_list_and_skips_empty_ids() -> None:
    st = state_from_storage_rows(
        [{"chunk_id": "x" * 8, "video_id": "v", "text": "t", "embedding": [1.0, "bad"]}],
        [{"video_id": "", "title": "skip"}],
        [{"entity_id": "", "kind": "person"}],
        "small",
    )
    assert st.chunks["x" * 8].embedding is None
    assert st.videos == {}
    assert st.entities == {}


@pytest.mark.unit
def test_state_from_storage_rows_entity_kind_and_aliases() -> None:
    st = state_from_storage_rows(
        [{"chunk_id": "c" * 8, "video_id": "v", "text": "t"}],
        [{"video_id": "v", "title": "V"}],
        [
            {"entity_id": "e1", "kind": "bogus", "canonical_name": "E"},
            {"entity_id": "e2", "kind": "location", "aliases": "not-list"},
        ],
        "small",
    )
    assert st.entities["e1"].kind == "topic"
    assert st.entities["e2"].aliases == []
