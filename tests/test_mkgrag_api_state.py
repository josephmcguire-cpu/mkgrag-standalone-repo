"""mkgrag_api.state coverage."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from mkgrag_api import state as state_mod
from mkgrag_api.settings import reset_settings_cache
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository


@pytest.fixture(autouse=True)
def clean_repo_and_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    state_mod.reset_graph_rag_repo()
    reset_settings_cache()
    monkeypatch.delenv("MKGRAG_BACKEND", raising=False)
    monkeypatch.delenv("NEO4J_URI", raising=False)
    monkeypatch.delenv("NEO4J_PASSWORD", raising=False)
    monkeypatch.delenv("MKGRAG_DEFAULT_DATASET", raising=False)
    yield
    state_mod.reset_graph_rag_repo()
    reset_settings_cache()


@pytest.mark.unit
def test_get_graph_rag_repo_memory_auto_seeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKGRAG_BACKEND", "memory")
    monkeypatch.setenv("MKGRAG_AUTO_SEED_MEMORY", "true")
    reset_settings_cache()
    repo = state_mod.get_graph_rag_repo()
    assert isinstance(repo, MemoryGraphRagRepository)
    assert len(repo.state.chunks) > 0


@pytest.mark.unit
def test_get_graph_rag_repo_default_dataset_invalid_falls_back_small(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKGRAG_BACKEND", "memory")
    monkeypatch.setenv("MKGRAG_DEFAULT_DATASET", "not-a-real-dataset")
    reset_settings_cache()
    repo = state_mod.get_graph_rag_repo()
    assert isinstance(repo, MemoryGraphRagRepository)
    for ch in repo.state.chunks.values():
        assert ch.dataset == "small"


@pytest.mark.unit
@pytest.mark.unit
@patch("neo4j.GraphDatabase.driver")
def test_get_graph_rag_repo_neo4j_backend(mock_driver: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKGRAG_BACKEND", "neo4j")
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
    monkeypatch.setenv("NEO4J_PASSWORD", "secret")
    reset_settings_cache()
    mock_driver.return_value = MagicMock()
    state_mod.reset_graph_rag_repo()
    repo = state_mod.get_graph_rag_repo()
    assert isinstance(repo, Neo4jGraphRagRepository)
    repo.close()


def test_reset_and_set_graph_rag_repo() -> None:
    reset_settings_cache()
    custom = MemoryGraphRagRepository()
    state_mod.set_graph_rag_repo(custom)
    assert state_mod.get_graph_rag_repo() is custom
    state_mod.reset_graph_rag_repo()
    state_mod.set_graph_rag_repo(None)
    # next get creates fresh
    r2 = state_mod.get_graph_rag_repo()
    assert r2 is not custom
