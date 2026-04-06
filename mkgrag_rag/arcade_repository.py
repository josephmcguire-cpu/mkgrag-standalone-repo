"""ArcadeDB-backed repository: hydrate :class:`GraphRagState` then delegate search to memory logic."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from mkgrag_rag.arcade_client import ArcadeDbHttpClient
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import (
    ChannelRecord,
    DatasetName,
    EntityRecord,
    GraphRagSearchRequest,
    GraphRagSearchResponse,
    GraphSubgraph,
    TranscriptChunkRecord,
    VideoRecord,
)
from mkgrag_rag.seed import load_superhero_synthetic_corpus
from mkgrag_rag.state import GraphRagState

log = logging.getLogger(__name__)


def _float_list(val: Any) -> list[float] | None:
    if val is None:
        return None
    if isinstance(val, list):
        try:
            return [float(x) for x in val]
        except (TypeError, ValueError):
            return None
    return None


def _parse_select_rows(payload: Any) -> list[dict[str, Any]]:
    """Best-effort unwrap ArcadeDB HTTP ``result`` shapes."""
    if not isinstance(payload, dict):
        return []
    res = payload.get("result")
    if isinstance(res, list):
        return [x for x in res if isinstance(x, dict)]
    return []


def _state_from_arcade_rows(
    chunk_rows: list[dict[str, Any]],
    video_rows: list[dict[str, Any]],
    entity_rows: list[dict[str, Any]],
    dataset: DatasetName,
) -> GraphRagState:
    state = GraphRagState()
    for row in chunk_rows:
        cid = str(row.get("chunk_id") or "")
        vid = str(row.get("video_id") or "")
        if not cid or not vid:
            continue
        ch = TranscriptChunkRecord(
            chunk_id=cid,
            video_id=vid,
            start_sec=float(row.get("start_sec") or 0),
            end_sec=float(row.get("end_sec") or 0),
            text=str(row.get("text") or ""),
            dataset=dataset,
            embedding=_float_list(row.get("embedding")),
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


class ArcadeGraphRagRepository:
    """Loads vertices into memory; suitable for small / demo datasets."""

    def __init__(
        self,
        client: ArcadeDbHttpClient,
        *,
        embedding_dim: int = 384,
        auto_seed_if_empty: bool = True,
    ) -> None:
        self._client = client
        self._embedding_dim = embedding_dim
        self._auto_seed = auto_seed_if_empty
        self._mem = MemoryGraphRagRepository()
        self._bootstrapped = False

    @property
    def state(self) -> GraphRagState:
        """Last hydrated in-memory projection (may be empty until first search)."""
        return self._mem.state

    def replace_state(self, state: GraphRagState) -> None:
        self._mem.replace_state(state)

    def _ensure_bootstrap(self) -> None:
        if self._bootstrapped:
            return
        self._bootstrapped = True
        try:
            self._client.server_command(f"create database {self._client.database}")
        except httpx.HTTPStatusError as e:
            body = (e.response.text[:200] if e.response is not None else "") or ""
            if e.response is not None and e.response.status_code >= 500:
                log.warning("mkgrag arcadedb create database: %s %s", e, body)
            # 409 / duplicate database name → ignore
        except Exception as e:  # pragma: no cover - network
            log.warning("mkgrag arcadedb bootstrap: %s", e)

        for stmt in (
            "CREATE VERTEX TYPE Video IF NOT EXISTS",
            "CREATE VERTEX TYPE TranscriptChunk IF NOT EXISTS",
            "CREATE VERTEX TYPE Entity IF NOT EXISTS",
            "CREATE VERTEX TYPE Channel IF NOT EXISTS",
        ):
            try:
                self._client.sql(stmt)
            except Exception as e:  # pragma: no cover
                log.debug("mkgrag schema %s: %s", stmt, e)

    def _hydrate_from_arcade(self, dataset: DatasetName) -> None:
        self._ensure_bootstrap()
        try:
            chunk_rows = _parse_select_rows(
                self._client.sql(
                    "SELECT FROM TranscriptChunk WHERE dataset = :ds",
                    params={"ds": dataset},
                )
            )
            video_rows = _parse_select_rows(
                self._client.sql("SELECT FROM Video WHERE dataset = :ds", params={"ds": dataset})
            )
            entity_rows = _parse_select_rows(self._client.sql("SELECT FROM Entity"))
        except Exception as e:  # pragma: no cover
            log.warning("mkgrag arcade hydrate failed: %s", e)
            if self._auto_seed:
                fresh = MemoryGraphRagRepository()
                load_superhero_synthetic_corpus(fresh, dataset=dataset, embedding_dim=self._embedding_dim)
                self._mem.replace_state(fresh.state)
            else:
                self._mem.replace_state(GraphRagState())
            return

        if chunk_rows:
            state = _state_from_arcade_rows(chunk_rows, video_rows, entity_rows, dataset)
            self._mem.replace_state(state)
            return

        if self._auto_seed:
            fresh = MemoryGraphRagRepository()
            load_superhero_synthetic_corpus(fresh, dataset=dataset, embedding_dim=self._embedding_dim)
            try:
                self._push_seed_to_arcade(fresh, dataset)
            except Exception as e:  # pragma: no cover
                log.warning("mkgrag push seed to arcade failed (using in-process state): %s", e)
            self._mem.replace_state(fresh.state)
            return

        self._mem.replace_state(GraphRagState())

    def _push_seed_to_arcade(self, mem: MemoryGraphRagRepository, dataset: DatasetName) -> None:
        """Insert synthetic vertices when Arcade is empty (demo only)."""
        for c in mem.state.channels.values():
            self._client.sql(
                "CREATE VERTEX Channel SET channel_id = :cid, title = :t",
                params={"cid": c.channel_id, "t": c.title},
            )
        for v in mem.state.videos.values():
            if v.dataset != dataset:
                continue
            self._client.sql(
                "CREATE VERTEX Video SET video_id = :vid, title = :title, "
                "description = :desc, channel_id = :ch, duration_sec = :dur, "
                "dataset = :ds, webpage_url = :url",
                params={
                    "vid": v.video_id,
                    "title": v.title,
                    "desc": v.description,
                    "ch": v.channel_id,
                    "dur": v.duration_sec,
                    "ds": dataset,
                    "url": v.webpage_url,
                },
            )
        for e in mem.state.entities.values():
            self._client.sql(
                "CREATE VERTEX Entity SET entity_id = :eid, kind = :k, canonical_name = :cn",
                params={"eid": e.entity_id, "k": e.kind, "cn": e.canonical_name},
            )
        for ch in mem.state.chunks.values():
            if ch.dataset != dataset:
                continue
            emb = ch.embedding or []
            self._client.sql(
                "CREATE VERTEX TranscriptChunk SET chunk_id = :cid, video_id = :vid, "
                "start_sec = :ss, end_sec = :es, text = :tx, dataset = :ds, "
                "embedding = :emb, embedding_model_id = :mid, "
                "mention_entities = :ment",
                params={
                    "cid": ch.chunk_id,
                    "vid": ch.video_id,
                    "ss": ch.start_sec,
                    "es": ch.end_sec,
                    "tx": ch.text,
                    "ds": dataset,
                    "emb": emb,
                    "mid": ch.embedding_model_id or "",
                    "ment": list(mem.state.chunk_entities.get(ch.chunk_id, ())),
                },
            )

    def search(
        self,
        request: GraphRagSearchRequest,
        query_embedding: list[float],
    ) -> GraphRagSearchResponse:
        self._hydrate_from_arcade(request.dataset)
        return self._mem.search(request, query_embedding)

    def subgraph_for_chunk(
        self,
        chunk_id: str,
        hop_limit: int,
        *,
        dataset: DatasetName = "small",
    ) -> GraphSubgraph:
        self._hydrate_from_arcade(dataset)
        return self._mem.subgraph_for_chunk(chunk_id, hop_limit, dataset=dataset)

    def upsert_catalog_asset(
        self,
        video: VideoRecord,
        chunks: list[TranscriptChunkRecord],
        *,
        dataset: DatasetName = "catalog",
    ) -> None:
        """Persist library-ingest video + transcript chunks to ArcadeDB (``dataset=catalog``)."""
        self._ensure_bootstrap()
        vid = video.video_id
        try:
            self._client.sql(
                "DELETE FROM TranscriptChunk WHERE video_id = :vid AND dataset = :ds",
                params={"vid": vid, "ds": dataset},
            )
        except Exception as e:  # pragma: no cover - dialect
            log.debug("mkgrag arcade delete chunks: %s", e)
        try:
            self._client.sql("DELETE FROM Video WHERE video_id = :vid AND dataset = :ds", params={"vid": vid, "ds": dataset})
        except Exception as e:  # pragma: no cover
            log.debug("mkgrag arcade delete video: %s", e)
        chid = video.channel_id or "mam"
        try:
            self._client.sql(
                "CREATE VERTEX Channel SET channel_id = :cid, title = :t",
                params={"cid": chid, "t": chid},
            )
        except Exception:
            pass
        self._client.sql(
            "CREATE VERTEX Video SET video_id = :vid, title = :title, "
            "description = :desc, channel_id = :ch, duration_sec = :dur, "
            "dataset = :ds, webpage_url = :url",
            params={
                "vid": video.video_id,
                "title": video.title,
                "desc": video.description,
                "ch": chid,
                "dur": video.duration_sec,
                "ds": dataset,
                "url": video.webpage_url,
            },
        )
        mem = self._mem
        mem.purge_video_dataset(vid, dataset)
        mem.upsert_channel(ChannelRecord(channel_id=chid, title=chid))
        mem.upsert_video(video.model_copy(update={"channel_id": chid, "dataset": dataset}))
        for ch in chunks:
            if ch.dataset != dataset:
                continue
            self._client.sql(
                "CREATE VERTEX TranscriptChunk SET chunk_id = :cid, video_id = :vid, "
                "start_sec = :ss, end_sec = :es, text = :tx, dataset = :ds, "
                "embedding = :emb, embedding_model_id = :mid, "
                "mention_entities = :ment",
                params={
                    "cid": ch.chunk_id,
                    "vid": ch.video_id,
                    "ss": ch.start_sec,
                    "es": ch.end_sec,
                    "tx": ch.text,
                    "ds": dataset,
                    "emb": ch.embedding or [],
                    "mid": ch.embedding_model_id or "",
                    "ment": list(mem.state.chunk_entities.get(ch.chunk_id, ())),
                },
            )
            mem.upsert_chunk(ch)

    def close(self) -> None:
        """Release HTTP connections (tests / shutdown)."""
        self._client.close()
