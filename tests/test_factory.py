"""``create_graph_rag_repository`` (``mkgrag_rag.factory``).

- ``MKGRAG_BACKEND`` not ``neo4j``, or ``neo4j`` with empty ``NEO4J_URI`` → ``MemoryGraphRagRepository``.
- ``neo4j`` with a non-empty URI → ``Neo4jGraphRagRepository`` (Bolt driver is mocked via
  ``@patch("neo4j.GraphDatabase.driver")``).
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository

pytestmark = pytest.mark.unit


def test_factory_memory_by_default() -> None:
    s = SimpleNamespace(mkgrag_backend="memory", neo4j_uri="")
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, MemoryGraphRagRepository)


@patch("neo4j.GraphDatabase.driver")
def test_factory_neo4j_when_configured(mock_driver: MagicMock) -> None:
    mock_driver.return_value = MagicMock()
    s = SimpleNamespace(
        mkgrag_backend="neo4j",
        neo4j_uri="bolt://localhost:7687",
        neo4j_user="neo4j",
        neo4j_password="x",
        neo4j_database="neo4j",
        embedding_dim=384,
        mkgrag_auto_seed_neo4j=False,
    )
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, Neo4jGraphRagRepository)
    mock_driver.assert_called_once_with("bolt://localhost:7687", auth=("neo4j", "x"))


@patch("neo4j.GraphDatabase.driver")
def test_factory_neo4j_auth_none_when_bolt_auth_disabled(mock_driver: MagicMock) -> None:
    mock_driver.return_value = MagicMock()
    s = SimpleNamespace(
        mkgrag_backend="neo4j",
        neo4j_uri="bolt://localhost:7687",
        neo4j_user="neo4j",
        neo4j_password="ignored",
        neo4j_database="neo4j",
        embedding_dim=384,
        mkgrag_auto_seed_neo4j=False,
        neo4j_bolt_auth_disabled=True,
    )
    repo = create_graph_rag_repository(s)
    assert isinstance(repo, Neo4jGraphRagRepository)
    mock_driver.assert_called_once_with("bolt://localhost:7687")
