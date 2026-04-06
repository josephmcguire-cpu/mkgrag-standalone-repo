"""ArcadeGraphRagRepository with a stub HTTP client (no network)."""

from __future__ import annotations

from typing import Any

import pytest

from mkgrag_rag.arcade_repository import ArcadeGraphRagRepository
from mkgrag_rag.models import GraphRagSearchRequest
from mkgrag_rag.seed import stable_fake_embedding


class _StubClient:
    database = "mkgrag"

    def __init__(self) -> None:
        self.mode = "empty"

    def server_command(self, _cmd: str) -> dict[str, Any]:
        return {}

    def sql(self, cmd: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self.mode == "rows" and "FROM TranscriptChunk" in cmd:
            return {
                "result": [
                    {
                        "chunk_id": "c1",
                        "video_id": "v1",
                        "start_sec": 0.0,
                        "end_sec": 1.0,
                        "text": "metal suit flying hero test",
                        "embedding": list(stable_fake_embedding("metal suit flying hero test", 16)),
                        "mention_entities": [],
                        "dataset": "small",
                    }
                ]
            }
        if "FROM TranscriptChunk" in cmd:
            return {"result": []}
        if "FROM Video" in cmd:
            return {
                "result": [
                    {
                        "video_id": "v1",
                        "title": "T",
                        "description": "",
                        "channel_id": "",
                        "duration_sec": 10.0,
                        "dataset": "small",
                        "webpage_url": "",
                    }
                ]
            }
        if "FROM Entity" in cmd:
            return {"result": []}
        return {"result": []}

    def close(self) -> None:
        pass


@pytest.mark.unit
def test_arcade_repo_search_seeds_when_empty() -> None:
    stub = _StubClient()
    repo = ArcadeGraphRagRepository(stub, embedding_dim=16, auto_seed_if_empty=True)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=4)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits
    repo.close()


@pytest.mark.unit
def test_arcade_repo_search_uses_remote_rows() -> None:
    stub = _StubClient()
    stub.mode = "rows"
    repo = ArcadeGraphRagRepository(stub, embedding_dim=16, auto_seed_if_empty=False)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=2)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits and out.hits[0].chunk_id == "c1"
    repo.close()


@pytest.mark.unit
def test_arcade_repo_no_auto_seed_empty() -> None:
    stub = _StubClient()
    repo = ArcadeGraphRagRepository(stub, embedding_dim=8, auto_seed_if_empty=False)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="x", dataset="small", top_k=2)
    out = repo.search(req, [0.1] * 8)
    assert out.hits == []
    repo.close()
