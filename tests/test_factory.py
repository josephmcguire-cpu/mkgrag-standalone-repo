"""Repository factory."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from mkgrag_rag.arcade_repository import ArcadeGraphRagRepository
from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.memory_repository import MemoryGraphRagRepository


@pytest.mark.unit
def test_factory_memory_default() -> None:
    s = SimpleNamespace(mkgrag_backend="memory", arcadedb_http_url="")
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, MemoryGraphRagRepository)


@pytest.mark.unit
def test_factory_arcade_when_configured() -> None:
    s = SimpleNamespace(
        mkgrag_backend="arcadedb",
        arcadedb_http_url="http://localhost:2480",
        arcadedb_user="root",
        arcadedb_password="x",
        arcadedb_database="mkgrag",
        embedding_dim=384,
        mkgrag_auto_seed_arcade=False,
    )
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, ArcadeGraphRagRepository)
    repo.close()
