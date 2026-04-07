"""Extra memory repository and state coverage."""

from __future__ import annotations

import pytest

from mkgrag_rag.memory_repository import (
    MemoryGraphRagRepository,
    ego_graph_from_state,
    filter_state_by_dataset,
)
from mkgrag_rag.models import TranscriptChunkRecord, VideoRecord
from mkgrag_rag.seed import load_superhero_synthetic_corpus, stable_fake_embedding
from mkgrag_rag.state import GraphRagState


@pytest.mark.unit
def test_subgraph_unknown_chunk() -> None:
    repo = MemoryGraphRagRepository()
    sg = repo.subgraph_for_chunk("nope", 2)
    assert sg.nodes == []


@pytest.mark.unit
def test_subgraph_second_hop_siblings() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=8, embed=lambda t: stable_fake_embedding(t, 8))
    vid = "fixture:yt:superhero_one"
    cids = repo.state.video_chunks.get(vid, [])
    assert len(cids) >= 2
    sg = repo.subgraph_for_chunk(cids[0], 2)
    assert len(sg.nodes) >= 3


@pytest.mark.unit
def test_replace_state() -> None:
    repo = MemoryGraphRagRepository()
    st = GraphRagState()
    st.chunks["x"] = TranscriptChunkRecord(
        chunk_id="x",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="t",
        embedding=[1.0],
    )
    repo.replace_state(st)
    assert "x" in repo.state.chunks


@pytest.mark.unit
def test_subgraph_filter_strips_orphan_chunk_ids_from_index() -> None:
    """filter_state_by_dataset drops chunk ids not present in chunks (hydrated-graph shape)."""
    repo = MemoryGraphRagRepository()
    repo.upsert_video(VideoRecord(video_id="v", title="t", dataset="small"))
    repo.upsert_chunk(
        TranscriptChunkRecord(
            chunk_id="c1",
            video_id="v",
            start_sec=0,
            end_sec=1,
            text="a",
            dataset="small",
            embedding=[1.0, 0.0],
        )
    )
    repo.state.video_chunks["v"] = ["c1", "ghost"]
    st = filter_state_by_dataset(repo.state, "small")
    assert st.video_chunks.get("v") == ["c1"]


@pytest.mark.unit
def test_ego_graph_skips_stale_chunk_id_in_video_index() -> None:
    """ego_graph_from_state tolerates stale ids in video_chunks (defensive branch)."""
    st = GraphRagState()
    st.videos["v"] = VideoRecord(video_id="v", title="t", dataset="small")
    st.chunks["c1"] = TranscriptChunkRecord(
        chunk_id="c1",
        video_id="v",
        start_sec=0,
        end_sec=1,
        text="a",
        dataset="small",
        embedding=[1.0, 0.0],
    )
    st.video_chunks["v"] = ["c1", "missing_record"]
    sg = ego_graph_from_state(st, "c1", 2)
    ids = {n["id"] for n in sg.nodes}
    assert "TranscriptChunk:c1" in ids
    assert "TranscriptChunk:missing_record" not in ids


@pytest.mark.unit
def test_purge_video_dataset_removes_video_and_chunks() -> None:
    repo = MemoryGraphRagRepository()
    repo.upsert_video(VideoRecord(video_id="vx", title="t", dataset="catalog"))
    repo.upsert_chunk(
        TranscriptChunkRecord(
            chunk_id="cx",
            video_id="vx",
            start_sec=0,
            end_sec=1,
            text="x",
            dataset="catalog",
            embedding=[1.0],
        )
    )
    repo.purge_video_dataset("vx", "catalog")
    assert "vx" not in repo.state.videos
    assert "cx" not in repo.state.chunks


@pytest.mark.unit
def test_filter_state_by_dataset() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=8, embed=lambda t: stable_fake_embedding(t, 8))
    out = filter_state_by_dataset(repo.state, "small")
    assert len(out.chunks) == len(repo.state.chunks)
    v = VideoRecord(video_id="v2", title="other", dataset="medium")
    repo.state.videos["v2"] = v
    out2 = filter_state_by_dataset(repo.state, "small")
    assert "v2" not in out2.videos
