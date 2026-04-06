"""Extra memory repository and state coverage."""

from __future__ import annotations

import pytest

from mkgrag_rag.memory_repository import MemoryGraphRagRepository, filter_state_by_dataset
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
def test_filter_state_by_dataset() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=8, embed=lambda t: stable_fake_embedding(t, 8))
    out = filter_state_by_dataset(repo.state, "small")
    assert len(out.chunks) == len(repo.state.chunks)
    v = VideoRecord(video_id="v2", title="other", dataset="medium")
    repo.state.videos["v2"] = v
    out2 = filter_state_by_dataset(repo.state, "small")
    assert "v2" not in out2.videos
