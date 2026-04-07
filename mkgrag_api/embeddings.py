"""FastEmbed helpers: query and batch text embedding using ``Settings.embedding_model_id``."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mkgrag_api.settings import Settings

log = logging.getLogger(__name__)
_model = None


def _embedding_row_to_list(row: Any) -> list[float]:
    if hasattr(row, "tolist"):
        row = row.tolist()
    return [float(x) for x in row]


def _get_model(settings: Settings):
    global _model
    if _model is None:
        from fastembed import TextEmbedding

        _model = TextEmbedding(model_name=settings.embedding_model_id)
    return _model


def embed_texts(texts: list[str], settings: Settings) -> list[list[float]]:
    model = _get_model(settings)
    raw = list(model.embed(texts))
    return [_embedding_row_to_list(row) for row in raw]


def embed_query(text: str, settings: Settings) -> list[float]:
    vecs = embed_texts([text], settings)
    return vecs[0] if vecs else [0.0] * settings.embedding_dim
