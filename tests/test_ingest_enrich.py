"""Ingest and enrichment pure helpers."""

from __future__ import annotations

import pytest

from mkgrag_rag.enrich import keyword_entity_guess, parse_entities_json, parse_entity_mentions_json
from mkgrag_rag.ingest import segments_to_chunks
from mkgrag_rag.models import EntityRecord


@pytest.mark.unit
def test_segments_to_chunks_ids() -> None:
    rows = segments_to_chunks(
        "vid",
        [(0.0, 1.0, "hello"), (1.0, 2.5, "world")],
        embed_text=lambda t: [float(len(t))],
        embedding_model_id="m",
    )
    assert len(rows) == 2
    assert rows[0].chunk_id != rows[1].chunk_id


@pytest.mark.unit
def test_parse_entity_mentions_json() -> None:
    raw = '[{"chunk_id":"c1","entity_id":"e1","confidence":0.9}]'
    m = parse_entity_mentions_json(raw)
    assert m[0].chunk_id == "c1"
    assert m[0].entity_id == "e1"


@pytest.mark.unit
def test_parse_entities_json_filters_kind() -> None:
    raw = (
        '[{"entity_id":"e1","kind":"person","canonical_name":"Pat"},'
        '{"entity_id":"bad","kind":"nope","canonical_name":"X"}]'
    )
    ents = parse_entities_json(raw)
    assert len(ents) == 1
    assert ents[0].entity_id == "e1"


@pytest.mark.unit
def test_keyword_entity_guess() -> None:
    cat = [
        EntityRecord(entity_id="e1", kind="person", canonical_name="Metal Suit Hero", aliases=["armored flyer"]),
    ]
    found = keyword_entity_guess("The armored flyer dives toward the bay", cat)
    assert "e1" in found
