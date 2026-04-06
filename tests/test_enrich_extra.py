"""Enrichment edge cases."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from mkgrag_rag.enrich import apply_mentions_to_index, parse_entities_json, parse_entity_mentions_json


@pytest.mark.unit
def test_parse_entity_mentions_invalid() -> None:
    assert parse_entity_mentions_json("") == []
    assert parse_entity_mentions_json("{}") == []
    assert parse_entity_mentions_json("[{}]") == []


@pytest.mark.unit
def test_parse_entities_malformed() -> None:
    assert parse_entities_json("") == []
    assert parse_entities_json('{"x":1}') == []


@pytest.mark.unit
def test_apply_mentions_calls_callback() -> None:
    m = MagicMock()
    apply_mentions_to_index(
        parse_entity_mentions_json('[{"chunk_id":"c","entity_id":"e"}]'),
        upsert_mention=m,
    )
    m.assert_called_once_with("c", "e")
