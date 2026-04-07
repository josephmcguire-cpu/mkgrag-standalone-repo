"""Build :class:`GraphRagState` from plain dict rows (Neo4j property maps or JSON-like blobs)."""

from __future__ import annotations

from typing import Any

from mkgrag_rag.models import (
    ChannelRecord,
    DatasetName,
    EntityRecord,
    TranscriptChunkRecord,
    VideoRecord,
)
from mkgrag_rag.state import GraphRagState


def _float_list(val: Any) -> list[float] | None:
    if val is None:
        return None
    if isinstance(val, list):
        try:
            return [float(x) for x in val]
        except (TypeError, ValueError):
            return None
    return None


def state_from_storage_rows(
    chunk_rows: list[dict[str, Any]],
    video_rows: list[dict[str, Any]],
    entity_rows: list[dict[str, Any]],
    dataset: DatasetName,
) -> GraphRagState:
    """Hydrate in-memory state from chunk / video / entity property dicts."""
    state = GraphRagState()
    for row in chunk_rows:
        cid = str(row.get("chunk_id") or "")
        vid = str(row.get("video_id") or "")
        if not cid or not vid:
            continue
        emb = _float_list(row.get("embedding"))
        ch = TranscriptChunkRecord(
            chunk_id=cid,
            video_id=vid,
            start_sec=float(row.get("start_sec") or 0),
            end_sec=float(row.get("end_sec") or 0),
            text=str(row.get("text") or ""),
            dataset=dataset,
            embedding=emb,
            embeddings={"transcript": emb} if emb else {},
            embedding_model_id=str(row.get("embedding_model_id") or "") or None,
        )
        state.chunks[cid] = ch
        state.video_chunks.setdefault(vid, []).append(cid)
        mentions = row.get("mention_entities") or []
        if isinstance(mentions, list):
            state.chunk_entities[cid] = {str(m) for m in mentions if m}
        else:
            state.chunk_entities[cid] = set()

    for row in video_rows:
        vid = str(row.get("video_id") or "")
        if not vid:
            continue
        state.videos[vid] = VideoRecord(
            video_id=vid,
            title=str(row.get("title") or vid),
            description=str(row.get("description") or ""),
            channel_id=str(row.get("channel_id") or ""),
            duration_sec=float(row.get("duration_sec") or 0),
            dataset=dataset,
            webpage_url=str(row.get("webpage_url") or ""),
        )
        chid = state.videos[vid].channel_id
        if chid:
            state.channels.setdefault(chid, ChannelRecord(channel_id=chid, title=chid))

    for row in entity_rows:
        eid = str(row.get("entity_id") or "")
        if not eid:
            continue
        kind = row.get("kind") or "topic"
        if kind not in ("person", "topic", "location", "franchise"):
            kind = "topic"
        aliases = row.get("aliases") if isinstance(row.get("aliases"), list) else []
        state.entities[eid] = EntityRecord(
            entity_id=eid,
            kind=kind,
            canonical_name=str(row.get("canonical_name") or eid),
            aliases=[str(a) for a in aliases],
        )
    return state
