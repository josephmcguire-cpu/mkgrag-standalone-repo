"""In-memory repository + synthetic seed."""

from __future__ import annotations

import pytest

from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import GraphRagSearchRequest
from mkgrag_rag.scoring import rank_chunks_for_query
from mkgrag_rag.seed import load_superhero_synthetic_corpus, stable_fake_embedding


def _emb16(t: str) -> list[float]:
    return stable_fake_embedding(t, 16)


def _emb32(t: str) -> list[float]:
    return stable_fake_embedding(t, 32)


@pytest.mark.unit
def test_stable_fake_embedding_normalized() -> None:
    v = stable_fake_embedding("hello", 8)
    assert len(v) == 8
    assert abs(sum(x * x for x in v) - 1.0) < 1e-6


@pytest.mark.unit
def test_seed_loads_chunks() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=16, embed=_emb16)
    assert len(repo.state.chunks) >= 3


@pytest.mark.unit
def test_search_finds_metal_hero_topic() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=32, embed=_emb32)
    qe = stable_fake_embedding("metal suit flying hero", 32)
    req = GraphRagSearchRequest(query="metal suit flying hero", top_k=4, dataset="small")
    ranked = rank_chunks_for_query(qe, req, repo.state)
    assert ranked
    top_ids = [r[0] for r in ranked[:3]]
    texts = [repo.state.chunks[i].text.lower() for i in top_ids]
    assert any("metal" in t or "armored" in t or "flying" in t for t in texts)


@pytest.mark.unit
def test_search_include_subgraph_non_empty_hits() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=32, embed=_emb32)
    qe = stable_fake_embedding("metal suit flying hero", 32)
    req = GraphRagSearchRequest(
        query="metal suit flying hero",
        top_k=4,
        dataset="small",
        include_subgraph=True,
    )
    out = repo.search(req, qe)
    assert out.subgraph is not None
    assert out.subgraph.nodes


@pytest.mark.unit
def test_subgraph_contains_video_and_chunk() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(repo, dataset="small", embedding_dim=16, embed=_emb16)
    cid = next(iter(repo.state.chunks))
    sg = repo.subgraph_for_chunk(cid, 2)
    labels = {n.get("group") for n in sg.nodes}
    assert "video" in labels or "chunk" in labels
