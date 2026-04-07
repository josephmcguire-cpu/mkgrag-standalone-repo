"""Property-based API contract tests via Schemathesis (OpenAPI → generated cases).

Covers every operation in the served OpenAPI schema: ``GET /health``, ``GET /graph-rag/health``,
``POST /graph-rag/search``, ``POST /graph-rag/seed-demo``.

The ASGI app is wired with an in-memory ``MemoryGraphRagRepository`` and ``MKGRAG_BACKEND=memory``.
Neo4j-backed behavior is exercised in unit tests (see ``tests/test_neo4j_repository_mocked.py``,
``tests/test_factory.py``, ``tests/test_mkgrag_api_state.py``) and does not require a live database.
"""

from __future__ import annotations

import pytest
import schemathesis
from hypothesis import settings
from schemathesis.config import ChecksConfig, ProjectConfig, ProjectsConfig, SchemathesisConfig
from schemathesis.core.result import Ok
from schemathesis.pytest import from_fixture

from mkgrag_api import state as api_state
from mkgrag_api.main import app
from mkgrag_api.routes import graph_rag_repo_dep
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.seed import load_superhero_synthetic_corpus, stable_fake_embedding


def _mkgrag_schemathesis_config() -> SchemathesisConfig:
    """Disable negative-data rejection: Pydantic accepts JSON Schema–invalid coercion (e.g. ``0`` as bool)."""
    checks = ChecksConfig.from_dict({"negative_data_rejection": {"enabled": False}})
    return SchemathesisConfig(projects=ProjectsConfig(default=ProjectConfig(checks=checks)))


@pytest.fixture
def small_repo() -> MemoryGraphRagRepository:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(
        repo,
        dataset="small",
        embedding_dim=8,
        embed=lambda t: stable_fake_embedding(t, 8),
    )
    return repo


@pytest.fixture
def mkgrag_openapi_schema(small_repo: MemoryGraphRagRepository, monkeypatch: pytest.MonkeyPatch):
    """In-memory MKGRAG API + fake embeddings; same wiring as ``test_mkgrag_api_routes.client``."""
    api_state.reset_graph_rag_repo()
    reset_settings_cache()
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            ollama_base_url="",
            whisper_base_url="",
        ),
    )
    monkeypatch.setattr(
        "mkgrag_api.state.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            mkgrag_auto_seed_memory=False,
            ollama_base_url="",
            whisper_base_url="",
        ),
    )

    def fake_embed_query(q: str, settings_obj: Settings) -> list[float]:
        return stable_fake_embedding(q, settings_obj.embedding_dim)

    monkeypatch.setattr("mkgrag_api.routes._embeddings.embed_query", fake_embed_query)

    app.dependency_overrides[graph_rag_repo_dep] = lambda: small_repo
    try:
        yield schemathesis.openapi.from_asgi("/openapi.json", app, config=_mkgrag_schemathesis_config())
    finally:
        app.dependency_overrides.clear()
        api_state.reset_graph_rag_repo()
        reset_settings_cache()


_lazy = from_fixture("mkgrag_openapi_schema")


@_lazy.parametrize()
@settings(max_examples=12, deadline=None)
@pytest.mark.api_schema
def test_mkgrag_api_matches_openapi(case: schemathesis.Case) -> None:
    """For each operation, generated requests must succeed per checks (incl. response schema)."""
    case.call_and_validate()


@pytest.mark.unit
def test_openapi_includes_all_documented_http_operations(mkgrag_openapi_schema) -> None:
    """Guardrail: if routes are added/removed, update expectations and Schemathesis coverage."""
    ops: list[tuple[str, str]] = []
    for result in mkgrag_openapi_schema.get_all_operations():
        assert isinstance(result, Ok), result
        op = result.ok()
        ops.append((op.method.upper(), op.path))
    ops.sort()
    assert ops == [
        ("GET", "/graph-rag/health"),
        ("GET", "/health"),
        ("POST", "/graph-rag/search"),
        ("POST", "/graph-rag/seed-demo"),
    ]
