"""Factory branches."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.memory_repository import MemoryGraphRagRepository


@pytest.mark.unit
def test_factory_neo4j_empty_uri_uses_memory() -> None:
    s = SimpleNamespace(mkgrag_backend="neo4j", neo4j_uri="   ")
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, MemoryGraphRagRepository)
