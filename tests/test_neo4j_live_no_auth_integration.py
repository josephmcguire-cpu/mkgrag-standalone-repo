"""Opt-in live Neo4j when the **server** has authentication disabled.

Use only with a database started using Docker ``NEO4J_AUTH=none`` on a **fresh** volume
(see Neo4j Operations Manual — Docker: ``NEO4J_AUTH`` does not override existing ``/data``).

Run::

    export MKGRAG_LIVE_NEO4J_NO_AUTH=1
    export NEO4J_URI=bolt://127.0.0.1:<bolt-port>
    # Tests force NEO4J_BOLT_AUTH_DISABLED=1 via monkeypatch
    uv run pytest tests/test_neo4j_live_no_auth_integration.py -v -m neo4j_live_no_auth

Or: ``make test-integration-neo4j-no-auth`` (expects no-auth Neo4j on ``NEO4J_URI``).
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from mkgrag_api.main import app
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_api.state import get_graph_rag_repo, reset_graph_rag_repo
from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository


def _skip_if_server_requires_credentials(uri: str) -> None:
    """Anonymous Bolt works only when Neo4j has auth disabled (e.g. ``NEO4J_AUTH=none``)."""
    from neo4j import GraphDatabase
    from neo4j.exceptions import AuthError

    drv = GraphDatabase.driver(uri)
    try:
        drv.verify_connectivity()
    except AuthError as e:
        pytest.skip(
            "Neo4j rejected anonymous Bolt (auth still enabled on this instance). "
            "Use a fresh volume with Docker NEO4J_AUTH=none, or do not set MKGRAG_LIVE_NEO4J_NO_AUTH. "
            f"Detail: {e}",
        )
    finally:
        drv.close()


def _live_neo4j_no_auth_enabled() -> bool:
    v = (os.environ.get("MKGRAG_LIVE_NEO4J_NO_AUTH") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _require_live_neo4j_no_auth(monkeypatch: pytest.MonkeyPatch) -> Settings:
    if not _live_neo4j_no_auth_enabled():
        pytest.skip(
            "Set MKGRAG_LIVE_NEO4J_NO_AUTH=1 to run live Neo4j no-auth tests "
            "(server must use NEO4J_AUTH=none on a fresh volume)",
        )
    monkeypatch.setenv("NEO4J_BOLT_AUTH_DISABLED", "1")
    reset_settings_cache()
    s = Settings()
    if not (s.neo4j_uri or "").strip():
        pytest.skip("NEO4J_URI must be set for live Neo4j no-auth tests")
    if not s.neo4j_bolt_auth_disabled:
        pytest.fail("NEO4J_BOLT_AUTH_DISABLED should be true after monkeypatch")
    _skip_if_server_requires_credentials(s.neo4j_uri.strip())
    return s


@pytest.mark.neo4j_live_no_auth
@pytest.mark.integration
def test_live_neo4j_no_auth_driver_verify_connectivity(monkeypatch: pytest.MonkeyPatch) -> None:
    s = _require_live_neo4j_no_auth(monkeypatch)
    from neo4j import GraphDatabase

    drv = GraphDatabase.driver(s.neo4j_uri)
    try:
        drv.verify_connectivity()
    finally:
        drv.close()


@pytest.mark.neo4j_live_no_auth
@pytest.mark.integration
def test_live_neo4j_no_auth_factory_verify(monkeypatch: pytest.MonkeyPatch) -> None:
    s = _require_live_neo4j_no_auth(monkeypatch)
    neo_settings = s.model_copy(update={"mkgrag_backend": "neo4j", "embedding_dim": 32})
    repo = create_graph_rag_repository(neo_settings)
    try:
        assert isinstance(repo, Neo4jGraphRagRepository)
        repo.verify_connectivity()
    finally:
        repo.close()


@pytest.mark.neo4j_live_no_auth
@pytest.mark.integration
def test_live_fastapi_graph_rag_health_neo4j_no_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    s = _require_live_neo4j_no_auth(monkeypatch)
    neo_settings = s.model_copy(update={"mkgrag_backend": "neo4j", "embedding_dim": 32})

    def _gs() -> Settings:
        return neo_settings

    reset_graph_rag_repo()
    monkeypatch.setattr("mkgrag_api.routes.get_settings", _gs)
    monkeypatch.setattr("mkgrag_api.state.get_settings", _gs)

    app.dependency_overrides.clear()
    try:
        with TestClient(app) as client:
            r = client.get("/graph-rag/health")
        assert r.status_code == 200
        body = r.json()
        assert body.get("backend") == "neo4j"
        repo_health = get_graph_rag_repo()
        assert isinstance(repo_health, Neo4jGraphRagRepository)
        repo_health.verify_connectivity()
    finally:
        try:
            repo = get_graph_rag_repo()
            close = getattr(repo, "close", None)
            if callable(close):
                close()
        except Exception:
            pass
        reset_graph_rag_repo()
        reset_settings_cache()
