"""Targeted branches for ≥99% mkgrag_rag coverage (non-Arcade modules)."""

from __future__ import annotations

import pytest

from mkgrag_rag.enrich import keyword_entity_guess, parse_entities_json, parse_entity_mentions_json
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import (
    EntityRecord,
    GraphRagSearchRequest,
    TranscriptChunkRecord,
    VideoRecord,
)
from mkgrag_rag.scoring import rank_chunks_for_query
from mkgrag_rag.state import GraphRagState


@pytest.mark.unit
def test_rank_skips_wrong_dataset_chunks() -> None:
    st = GraphRagState()
    st.chunks["a"] = TranscriptChunkRecord(
        chunk_id="a",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t",
        dataset="medium",
        embedding=[1.0, 0.0],
    )
    st.chunks["b"] = TranscriptChunkRecord(
        chunk_id="b",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t2",
        dataset="small",
        embedding=[0.0, 1.0],
    )
    st.videos["v"] = VideoRecord(video_id="v", title="T", dataset="small")
    req = GraphRagSearchRequest(query="q", dataset="small", top_k=2)
    ranked = rank_chunks_for_query([0.0, 1.0], req, st)
    assert [r[0] for r in ranked] == ["b"]


@pytest.mark.unit
def test_search_subgraph_when_no_hits() -> None:
    repo = MemoryGraphRagRepository()
    req = GraphRagSearchRequest(query="q", dataset="small", include_subgraph=True, top_k=2)
    out = repo.search(req, [1.0, 0.0])
    assert out.hits == []
    assert out.subgraph is not None
    assert out.subgraph.nodes == []


@pytest.mark.unit
def test_ego_graph_duplicate_node_and_missing_sibling() -> None:
    repo = MemoryGraphRagRepository()
    repo.upsert_video(VideoRecord(video_id="v", title="Vid", dataset="small"))
    c1 = TranscriptChunkRecord(
        chunk_id="c1",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t",
        dataset="small",
        embedding=[1.0],
    )
    c2 = TranscriptChunkRecord(
        chunk_id="c2",
        video_id="v",
        start_sec=1,
        end_sec=2,
        text="t2",
        dataset="small",
        embedding=[0.5],
    )
    repo.upsert_chunk(c1)
    repo.upsert_chunk(c2)
    repo.upsert_entity(EntityRecord(entity_id="e1", kind="topic", canonical_name="E", aliases=[]))
    repo.add_mention("c1", "e1")
    repo.state.video_chunks["v"] = ["c1", "c2", "c2", "ghost"]
    sg = repo.subgraph_for_chunk("c1", 2)
    assert any(n.get("group") == "topic" for n in sg.nodes)


@pytest.mark.unit
def test_enrich_parse_entity_branches() -> None:
    assert parse_entity_mentions_json("[1]") == []
    m = parse_entity_mentions_json(
        '[{"chunk_id":"c","entity_id":"e","confidence":"bad"}]',
    )
    assert m and m[0].confidence == 1.0


@pytest.mark.unit
def test_enrich_parse_entities_name_not_str() -> None:
    assert (
        parse_entities_json(
            '[{"entity_id":"e1","kind":"person","canonical_name":9}]',
        )
        == []
    )
    assert parse_entities_json("[1]") == []


@pytest.mark.unit
def test_keyword_skips_short_tokens() -> None:
    cat = [EntityRecord(entity_id="x", kind="person", canonical_name="Ab", aliases=["yz"])]
    assert keyword_entity_guess("ab yz mix", cat) == []
