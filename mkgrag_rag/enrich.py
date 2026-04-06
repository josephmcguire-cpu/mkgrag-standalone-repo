"""Entity linking helpers (LLM JSON + lightweight keyword fallback)."""

from __future__ import annotations

import json
import re
from typing import Any

from mkgrag_rag.models import EntityMentionLink, EntityRecord


def parse_entity_mentions_json(raw: str) -> list[EntityMentionLink]:
    """Parse a JSON array of ``{chunk_id, entity_id, confidence?}`` from an LLM."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out: list[EntityMentionLink] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        cid = row.get("chunk_id")
        eid = row.get("entity_id")
        if not isinstance(cid, str) or not isinstance(eid, str):
            continue
        conf = row.get("confidence", 1.0)
        try:
            c = float(conf)
        except (TypeError, ValueError):
            c = 1.0
        out.append(EntityMentionLink(chunk_id=cid, entity_id=eid, confidence=c))
    return out


def parse_entities_json(raw: str) -> list[EntityRecord]:
    """Parse ``[{entity_id, kind, canonical_name, aliases?}]`` for catalog upserts."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out: list[EntityRecord] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        eid = row.get("entity_id")
        kind = row.get("kind")
        name = row.get("canonical_name")
        if not isinstance(eid, str) or kind not in ("person", "topic", "location", "franchise"):
            continue
        if not isinstance(name, str):
            continue
        aliases = row.get("aliases") if isinstance(row.get("aliases"), list) else []
        out.append(
            EntityRecord(
                entity_id=eid,
                kind=kind,
                canonical_name=name,
                aliases=[str(a) for a in aliases],
            )
        )
    return out


def keyword_entity_guess(chunk_text: str, catalog: list[EntityRecord]) -> list[str]:
    """Return entity_ids whose canonical_name or alias appears as a whole word (case-insensitive)."""
    text_l = chunk_text.lower()
    found: list[str] = []
    for ent in catalog:
        names = [ent.canonical_name.lower()] + [a.lower() for a in ent.aliases]
        for n in names:
            if len(n) < 3:
                continue
            if re.search(rf"\b{re.escape(n)}\b", text_l):
                found.append(ent.entity_id)
                break
    return found


def apply_mentions_to_index(
    mentions: list[EntityMentionLink],
    *,
    upsert_mention: Any,
) -> None:
    """Call ``upsert_mention(chunk_id, entity_id)`` for each parsed link (test seam)."""
    for m in mentions:
        upsert_mention(m.chunk_id, m.entity_id)
