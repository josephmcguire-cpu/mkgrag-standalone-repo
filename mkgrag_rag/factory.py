"""Construct graph RAG repository from host settings (mam_common.Settings or tests)."""

from __future__ import annotations

from typing import Any

from mkgrag_rag.arcade_client import ArcadeDbHttpClient
from mkgrag_rag.arcade_repository import ArcadeGraphRagRepository
from mkgrag_rag.memory_repository import GraphRagRepository, MemoryGraphRagRepository


def create_graph_rag_repository(settings: Any) -> GraphRagRepository:
    """Return memory backend by default; ArcadeDB when ``mkgrag_backend=arcadedb`` and URL is set."""
    backend = str(getattr(settings, "mkgrag_backend", "memory") or "memory").lower().strip()
    if backend != "arcadedb":
        return MemoryGraphRagRepository()
    base = str(getattr(settings, "arcadedb_http_url", "") or "").strip()
    if not base:
        return MemoryGraphRagRepository()
    client = ArcadeDbHttpClient(
        base,
        database=str(getattr(settings, "arcadedb_database", "mkgrag")),
        user=str(getattr(settings, "arcadedb_user", "root")),
        password=str(getattr(settings, "arcadedb_password", "")),
    )
    return ArcadeGraphRagRepository(
        client,
        embedding_dim=int(getattr(settings, "embedding_dim", 384)),
        auto_seed_if_empty=bool(getattr(settings, "mkgrag_auto_seed_arcade", True)),
    )
