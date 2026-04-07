"""Build a ``GraphRagRepository`` from ``mkgrag_api.settings.Settings`` or test doubles with the same attributes."""

from __future__ import annotations

from typing import Any

from mkgrag_rag.memory_repository import GraphRagRepository, MemoryGraphRagRepository
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository


def create_graph_rag_repository(settings: Any) -> GraphRagRepository:
    """Return memory backend by default; Neo4j when ``mkgrag_backend=neo4j`` and URI is set."""
    backend = str(getattr(settings, "mkgrag_backend", "memory") or "memory").lower().strip()
    if backend != "neo4j":
        return MemoryGraphRagRepository()
    uri = str(getattr(settings, "neo4j_uri", "") or "").strip()
    if not uri:
        return MemoryGraphRagRepository()
    from neo4j import GraphDatabase

    user = str(getattr(settings, "neo4j_user", "neo4j") or "neo4j")
    password = str(getattr(settings, "neo4j_password", "") or "")
    database = str(getattr(settings, "neo4j_database", "neo4j") or "neo4j")
    no_auth = bool(getattr(settings, "neo4j_bolt_auth_disabled", False))
    driver = (
        GraphDatabase.driver(uri)
        if no_auth
        else GraphDatabase.driver(uri, auth=(user, password))
    )
    return Neo4jGraphRagRepository(
        driver,
        database=database,
        embedding_dim=int(getattr(settings, "embedding_dim", 384)),
        auto_seed_if_empty=bool(getattr(settings, "mkgrag_auto_seed_neo4j", True)),
    )
