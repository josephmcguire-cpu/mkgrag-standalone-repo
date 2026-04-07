"""mkgrag_api.embeddings coverage."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from mkgrag_api.embeddings import _embedding_row_to_list, embed_query, embed_texts
from mkgrag_api.settings import Settings


@pytest.mark.unit
def test_embedding_row_to_list_from_list() -> None:
    assert _embedding_row_to_list([0.5, 1.5]) == [0.5, 1.5]


@pytest.mark.unit
def test_embedding_row_to_list_from_tolist() -> None:
    row = MagicMock()
    row.tolist.return_value = [2.0, 3.0]
    assert _embedding_row_to_list(row) == [2.0, 3.0]


@pytest.mark.unit
def test_embed_texts_and_query(monkeypatch: pytest.MonkeyPatch) -> None:
    import mkgrag_api.embeddings as emb

    monkeypatch.setattr(emb, "_model", None, raising=False)

    fake_model = MagicMock()

    class Row:
        def tolist(self) -> list[float]:
            return [0.25, 0.75]

    fake_model.embed = MagicMock(return_value=iter([Row(), Row()]))

    settings = Settings(embedding_dim=2, embedding_model_id="test-model")

    with patch.object(emb, "_get_model", return_value=fake_model):
        out = embed_texts(["a", "b"], settings)
    assert len(out) == 2
    assert out[0] == [0.25, 0.75]

    fake_model.embed = MagicMock(return_value=iter([]))
    with patch.object(emb, "_get_model", return_value=fake_model):
        q = embed_query("x", settings)
    assert q == [0.0, 0.0]


@pytest.mark.unit
def test_get_model_lazy_init_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    import mkgrag_api.embeddings as emb

    monkeypatch.setattr(emb, "_model", None)
    instance = MagicMock()
    settings = Settings(embedding_model_id="test-id-for-cache")

    with patch("fastembed.TextEmbedding", return_value=instance) as te_cls:
        m1 = emb._get_model(settings)
        m2 = emb._get_model(settings)

    assert m1 is instance is m2
    te_cls.assert_called_once_with(model_name="test-id-for-cache")
