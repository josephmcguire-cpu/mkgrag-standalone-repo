"""Live Neo4j Bolt integration: driver, factory/repository, schema helper, and optional FastAPI health.

Opt-in (not in CI)::

    export MKGRAG_LIVE_NEO4J=1
    # NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE from .env or environment
    uv run pytest tests/test_neo4j_live_integration.py -v -m neo4j_live

Or: ``make test-integration-neo4j`` (reads ``NEO4J_*`` from ``.env``; set ``NEO4J_BOLT_AUTH_DISABLED=1`` when
the DB has no native auth, or use password auth + ``NEO4J_BOLT_AUTH_DISABLED=0`` for an existing credentialed volume).
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from mkgrag_api.main import app
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_api.state import get_graph_rag_repo, reset_graph_rag_repo
from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.models import GraphRagSearchRequest
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository, apply_neo4j_schema_constraints
from mkgrag_rag.seed import stable_fake_embedding


def _live_neo4j_enabled() -> bool:
    v = (os.environ.get("MKGRAG_LIVE_NEO4J") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _require_live_neo4j() -> Settings:
    if not _live_neo4j_enabled():
        pytest.skip("Set MKGRAG_LIVE_NEO4J=1 to run live Neo4j integration tests")
    reset_settings_cache()
    s = Settings()
    if not (s.neo4j_uri or "").strip():
        pytest.skip(
            "NEO4J_URI must be set (environment or .env in repo root) for live Neo4j tests",
        )
    return s


def _graph_database_driver(s: Settings):
    """Match ``create_graph_rag_repository`` / factory: no auth token when ``neo4j_bolt_auth_disabled``."""
    from neo4j import GraphDatabase

    if s.neo4j_bolt_auth_disabled:
        return GraphDatabase.driver(s.neo4j_uri)
    return GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))


@pytest.mark.neo4j_live
@pytest.mark.integration
def test_live_neo4j_driver_verify_connectivity() -> None:
    """Official driver handshake (same entry as ``create_graph_rag_repository``)."""
    s = _require_live_neo4j()
    drv = _graph_database_driver(s)
    try:
        drv.verify_connectivity()
    finally:
        drv.close()


@pytest.mark.neo4j_live
@pytest.mark.integration
def test_live_neo4j_session_execute_read_write_roundtrip() -> None:
    """Managed read + write transactions against the configured database."""
    s = _require_live_neo4j()

    label = "MkgragIntegrationProbe"
    nid = f"probe-{uuid.uuid4().hex[:12]}"

    def _read_tx(tx: object, expected: str) -> object:
        return (tx.run(  # type: ignore[attr-defined]
            f"MATCH (n:{label} {{id: $id}}) RETURN n.id AS id",
            id=expected,
        ).single())["id"]

    def _write_tx(tx: object, node_id: str) -> None:
        tx.run(  # type: ignore[attr-defined]
            f"MERGE (n:{label} {{id: $id}}) SET n.touched = true",
            id=node_id,
        )

    def _delete_tx(tx: object, node_id: str) -> None:
        tx.run(f"MATCH (n:{label} {{id: $id}}) DETACH DELETE n", id=node_id)  # type: ignore[attr-defined]

    drv = _graph_database_driver(s)
    try:
        with drv.session(database=s.neo4j_database) as session:
            session.execute_write(_write_tx, nid)
            got = session.execute_read(_read_tx, nid)
            assert got == nid
            session.execute_write(_delete_tx, nid)
    finally:
        drv.close()


@pytest.mark.neo4j_live
@pytest.mark.integration
def test_live_neo4j_factory_repository_search_and_close() -> None:
    """``create_graph_rag_repository`` + hydrate/search path (same as API factory)."""
    s = _require_live_neo4j()
    neo_settings = s.model_copy(update={"mkgrag_backend": "neo4j", "embedding_dim": 32})
    repo = create_graph_rag_repository(neo_settings)
    try:
        assert isinstance(repo, Neo4jGraphRagRepository)
        repo.verify_connectivity()
        req = GraphRagSearchRequest(query="hero trailer test live neo4j", dataset="small", top_k=3)
        qe = stable_fake_embedding(req.query, neo_settings.embedding_dim)
        out = repo.search(req, qe)
        assert out is not None
        assert isinstance(out.hits, list)
    finally:
        repo.close()


@pytest.mark.neo4j_live
@pytest.mark.integration
def test_live_neo4j_apply_schema_constraints_idempotent() -> None:
    """Uniqueness constraints used by MKGRAG MERGE (safe to run twice)."""
    s = _require_live_neo4j()
    drv = _graph_database_driver(s)
    try:
        apply_neo4j_schema_constraints(drv, database=s.neo4j_database)
        apply_neo4j_schema_constraints(drv, database=s.neo4j_database)
    finally:
        drv.close()


@pytest.mark.neo4j_live
@pytest.mark.integration
def test_live_fastapi_graph_rag_health_with_neo4j_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    """ASGI stack resolves repository via Bolt when settings use ``MKGRAG_BACKEND=neo4j``."""
    s = _require_live_neo4j()
    neo_settings = s.model_copy(update={"mkgrag_backend": "neo4j", "embedding_dim": 32})

    def _gs() -> Settings:
        return neo_settings

    reset_settings_cache()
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
        assert "chunk_count" in body
        assert "ollama" in body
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
