"""Lazy singleton for the process-wide ``GraphRagRepository`` (memory or Neo4j)."""

from __future__ import annotations

from typing import cast

from mkgrag_api.settings import get_settings
from mkgrag_rag.factory import create_graph_rag_repository
from mkgrag_rag.memory_repository import GraphRagRepository, MemoryGraphRagRepository
from mkgrag_rag.models import DatasetName
from mkgrag_rag.seed import load_superhero_synthetic_corpus

_repo: GraphRagRepository | None = None


def _dataset_name(raw: str) -> DatasetName:
    """Map env default to a seedable corpus size; ``catalog`` and unknown values use **small**."""
    s = (raw or "small").strip().lower()
    if s in ("small", "medium", "large"):
        return cast(DatasetName, s)
    return "small"


def get_graph_rag_repo() -> GraphRagRepository:
    global _repo
    if _repo is None:
        settings = get_settings()
        _repo = create_graph_rag_repository(settings)
        if (
            settings.mkgrag_auto_seed_memory
            and (settings.mkgrag_backend or "").lower().strip() == "memory"
            and isinstance(_repo, MemoryGraphRagRepository)
        ):
            load_superhero_synthetic_corpus(
                _repo,
                dataset=_dataset_name(settings.mkgrag_default_dataset),
                embedding_dim=settings.embedding_dim,
            )
    return _repo


def reset_graph_rag_repo() -> None:
    global _repo
    _repo = None


def set_graph_rag_repo(repo: GraphRagRepository | None) -> None:
    global _repo
    _repo = repo
