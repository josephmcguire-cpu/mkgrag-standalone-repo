"""Factory branches."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.memory_repository import MemoryGraphRagRepository


@pytest.mark.unit
def test_factory_arcadedb_empty_url_uses_memory() -> None:
    s = SimpleNamespace(mkgrag_backend="arcadedb", arcadedb_http_url="   ")
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, MemoryGraphRagRepository)
