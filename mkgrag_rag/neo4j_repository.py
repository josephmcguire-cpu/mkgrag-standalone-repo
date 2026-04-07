"""Neo4j Bolt-backed repository: hydrate :class:`GraphRagState` then delegate search to memory logic.

Uses the official driver's **read** / **write** transaction APIs (``execute_read`` /
``execute_write``) for correct routing, retries on transient errors, and one transactional
unit per seed / catalog upsert where practical.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from mkgrag_rag.graph_hydration import state_from_storage_rows
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import (
    ChannelRecord,
    DatasetName,
    GraphRagSearchRequest,
    GraphRagSearchResponse,
    GraphSubgraph,
    TranscriptChunkRecord,
    VideoRecord,
)
from mkgrag_rag.seed import load_superhero_synthetic_corpus
from mkgrag_rag.state import GraphRagState

if TYPE_CHECKING:
    from neo4j import Driver

log = logging.getLogger(__name__)

# Uniqueness on business keys (idempotent ``IF NOT EXISTS`` — Neo4j 5+).
_NEO4J_CONSTRAINT_CYPHERS: tuple[str, ...] = (
    "CREATE CONSTRAINT mkgrag_channel_id IF NOT EXISTS FOR (ch:Channel) REQUIRE ch.channel_id IS UNIQUE",
    "CREATE CONSTRAINT mkgrag_video_id IF NOT EXISTS FOR (v:Video) REQUIRE v.video_id IS UNIQUE",
    "CREATE CONSTRAINT mkgrag_chunk_id IF NOT EXISTS FOR (c:TranscriptChunk) REQUIRE c.chunk_id IS UNIQUE",
    "CREATE CONSTRAINT mkgrag_entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE",
)


def apply_neo4j_schema_constraints(driver: Any, *, database: str = "neo4j") -> None:
    """Create MKGRAG uniqueness constraints (safe to call repeatedly).

    Run once per database (e.g. from ``mkgrag-seed-neo4j`` or an admin migration).
    """

    def _constraints_tx(tx: Any) -> None:
        for stmt in _NEO4J_CONSTRAINT_CYPHERS:
            tx.run(stmt)

    with driver.session(database=database) as session:
        session.execute_write(_constraints_tx)


def _props_list_tx(tx: Any, cypher: str, **params: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    result = tx.run(cypher, **params)
    for record in result:
        p = record.get("props")
        if isinstance(p, dict):
            rows.append(dict(p))
    return rows


def _fetch_dataset_rx(tx: Any, dataset: DatasetName) -> tuple[list[dict], list[dict], list[dict]]:
    chunks = _props_list_tx(
        tx,
        "MATCH (c:TranscriptChunk) WHERE c.dataset = $ds RETURN properties(c) AS props",
        ds=dataset,
    )
    videos = _props_list_tx(
        tx,
        "MATCH (v:Video) WHERE v.dataset = $ds RETURN properties(v) AS props",
        ds=dataset,
    )
    entities = _props_list_tx(tx, "MATCH (e:Entity) RETURN properties(e) AS props")
    return chunks, videos, entities


def _write_seed_state_tx(tx: Any, mem: MemoryGraphRagRepository, dataset: DatasetName) -> None:
    for c in mem.state.channels.values():
        tx.run(
            "MERGE (ch:Channel {channel_id: $cid}) SET ch.title = $t",
            cid=c.channel_id,
            t=c.title,
        )
    for v in mem.state.videos.values():
        if v.dataset != dataset:
            continue
        tx.run(
            """
            MERGE (vid:Video {video_id: $video_id})
            SET vid.title = $title, vid.description = $desc, vid.channel_id = $ch,
                vid.duration_sec = $dur, vid.dataset = $ds, vid.webpage_url = $url
            """,
            video_id=v.video_id,
            title=v.title,
            desc=v.description,
            ch=v.channel_id,
            dur=v.duration_sec,
            ds=dataset,
            url=v.webpage_url,
        )
    for e in mem.state.entities.values():
        with suppress(Exception):
            tx.run(
                """
                MERGE (ent:Entity {entity_id: $eid})
                SET ent.kind = $k, ent.canonical_name = $cn
                """,
                eid=e.entity_id,
                k=e.kind,
                cn=e.canonical_name,
            )
    for ch in mem.state.chunks.values():
        if ch.dataset != dataset:
            continue
        emb = ch.embedding or []
        men = list(mem.state.chunk_entities.get(ch.chunk_id, ()))
        tx.run(
            """
            MERGE (c:TranscriptChunk {chunk_id: $cid})
            SET c.video_id = $vid, c.start_sec = $ss, c.end_sec = $es, c.text = $tx,
                c.dataset = $ds, c.embedding = $emb, c.embedding_model_id = $mid,
                c.mention_entities = $ment
            """,
            cid=ch.chunk_id,
            vid=ch.video_id,
            ss=ch.start_sec,
            es=ch.end_sec,
            tx=ch.text,
            ds=dataset,
            emb=emb,
            mid=ch.embedding_model_id or "",
            ment=men,
        )


def _catalog_replace_header_tx(
    tx: Any,
    *,
    vid: str,
    dataset: DatasetName,
    chid: str,
    video_id: str,
    title: str,
    desc: str,
    dur: float,
    url: str,
) -> None:
    tx.run(
        """
        MATCH (c:TranscriptChunk {video_id: $vid})
        WHERE c.dataset = $ds
        DETACH DELETE c
        """,
        vid=vid,
        ds=dataset,
    )
    tx.run(
        """
        MATCH (v:Video {video_id: $vid})
        WHERE v.dataset = $ds
        DETACH DELETE v
        """,
        vid=vid,
        ds=dataset,
    )
    tx.run(
        "MERGE (ch:Channel {channel_id: $cid}) SET ch.title = $t",
        cid=chid,
        t=chid,
    )
    tx.run(
        """
        MERGE (vo:Video {video_id: $video_id})
        SET vo.title = $title, vo.description = $desc, vo.channel_id = $ch,
            vo.duration_sec = $dur, vo.dataset = $ds, vo.webpage_url = $url
        """,
        video_id=video_id,
        title=title,
        desc=desc,
        ch=chid,
        dur=dur,
        ds=dataset,
        url=url,
    )


def _catalog_merge_chunks_tx(tx: Any, chunk_params: list[dict[str, Any]]) -> None:
    for p in chunk_params:
        tx.run(
            """
            MERGE (c:TranscriptChunk {chunk_id: $cid})
            SET c.video_id = $vid, c.start_sec = $ss, c.end_sec = $es, c.text = $tx,
                c.dataset = $ds, c.embedding = $emb, c.embedding_model_id = $mid,
                c.mention_entities = $ment
            """,
            **p,
        )


class Neo4jGraphRagRepository:
    """Loads graph vertices into memory; same search path as :class:`MemoryGraphRagRepository`."""

    def __init__(
        self,
        driver: Driver,
        *,
        database: str = "neo4j",
        embedding_dim: int = 384,
        auto_seed_if_empty: bool = True,
    ) -> None:
        self._driver = driver
        self._database = database
        self._embedding_dim = embedding_dim
        self._auto_seed = auto_seed_if_empty
        self._mem = MemoryGraphRagRepository()

    @property
    def state(self) -> GraphRagState:
        return self._mem.state

    def replace_state(self, state: GraphRagState) -> None:
        self._mem.replace_state(state)

    def close(self) -> None:
        self._driver.close()

    def verify_connectivity(self) -> None:
        """Confirm the Bolt driver can reach the server (raises on auth or network errors)."""
        self._driver.verify_connectivity()

    def _hydrate_from_neo4j(self, dataset: DatasetName) -> None:
        try:
            with self._driver.session(database=self._database) as session:
                chunk_rows, video_rows, entity_rows = session.execute_read(_fetch_dataset_rx, dataset)
        except Exception as e:
            log.warning("mkgrag neo4j hydrate failed: %s", e)
            if self._auto_seed:
                fresh = MemoryGraphRagRepository()
                load_superhero_synthetic_corpus(fresh, dataset=dataset, embedding_dim=self._embedding_dim)
                self._mem.replace_state(fresh.state)
            else:
                self._mem.replace_state(GraphRagState())
            return

        if chunk_rows:
            state = state_from_storage_rows(chunk_rows, video_rows, entity_rows, dataset)
            self._mem.replace_state(state)
            return

        if self._auto_seed:
            fresh = MemoryGraphRagRepository()
            load_superhero_synthetic_corpus(fresh, dataset=dataset, embedding_dim=self._embedding_dim)
            try:
                with self._driver.session(database=self._database) as session:
                    session.execute_write(_write_seed_state_tx, fresh, dataset)
            except Exception as e:
                log.warning("mkgrag push seed to neo4j failed (using in-process state): %s", e)
            self._mem.replace_state(fresh.state)
            return

        self._mem.replace_state(GraphRagState())

    def _push_seed_to_neo4j(self, tx: Any, mem: MemoryGraphRagRepository, dataset: DatasetName) -> None:
        """Write in-memory seed to Neo4j using the caller's transaction (``tx.run``)."""
        _write_seed_state_tx(tx, mem, dataset)

    def write_memory_to_neo4j(self, dataset: DatasetName) -> None:
        """Persist current in-memory graph to Neo4j (MERGE upserts) in one write transaction."""
        with self._driver.session(database=self._database) as session:
            session.execute_write(_write_seed_state_tx, self._mem, dataset)

    def ensure_search_embeddings(
        self,
        request: GraphRagSearchRequest,
        embed_texts: Callable[[list[str]], list[list[float]]],
        *,
        model_id: str,
    ) -> tuple[int, float]:
        self._hydrate_from_neo4j(request.dataset)
        return self._mem.ensure_search_embeddings(request, embed_texts, model_id=model_id)

    def search(
        self,
        request: GraphRagSearchRequest,
        query_embedding: list[float],
    ) -> GraphRagSearchResponse:
        self._hydrate_from_neo4j(request.dataset)
        return self._mem.search(request, query_embedding)

    def subgraph_for_chunk(
        self,
        chunk_id: str,
        hop_limit: int,
        *,
        dataset: DatasetName = "small",
    ) -> GraphSubgraph:
        self._hydrate_from_neo4j(dataset)
        return self._mem.subgraph_for_chunk(chunk_id, hop_limit, dataset=dataset)

    def upsert_catalog_asset(
        self,
        video: VideoRecord,
        chunks: list[TranscriptChunkRecord],
        *,
        dataset: DatasetName = "catalog",
    ) -> None:
        """Replace catalog video + chunks in Neo4j for one ``video_id``."""
        vid = video.video_id
        chid = video.channel_id or "mam"
        mem = self._mem

        mention_snap = {
            ch.chunk_id: list(mem.state.chunk_entities.get(ch.chunk_id, ()))
            for ch in chunks
            if ch.dataset == dataset
        }

        with self._driver.session(database=self._database) as session:
            session.execute_write(
                _catalog_replace_header_tx,
                vid=vid,
                dataset=dataset,
                chid=chid,
                video_id=video.video_id,
                title=video.title,
                desc=video.description,
                dur=video.duration_sec,
                url=video.webpage_url,
            )

        mem.purge_video_dataset(vid, dataset)
        mem.upsert_channel(ChannelRecord(channel_id=chid, title=chid))
        mem.upsert_video(video.model_copy(update={"channel_id": chid, "dataset": dataset}))

        chunk_params: list[dict[str, Any]] = []
        for ch in chunks:
            if ch.dataset != dataset:
                continue
            emb = ch.embedding or []
            men = mention_snap.get(ch.chunk_id, [])
            chunk_params.append(
                {
                    "cid": ch.chunk_id,
                    "vid": ch.video_id,
                    "ss": ch.start_sec,
                    "es": ch.end_sec,
                    "tx": ch.text,
                    "ds": dataset,
                    "emb": emb,
                    "mid": ch.embedding_model_id or "",
                    "ment": men,
                }
            )

        if chunk_params:
            with self._driver.session(database=self._database) as session:
                session.execute_write(_catalog_merge_chunks_tx, chunk_params)

        for ch in chunks:
            if ch.dataset == dataset:
                mem.upsert_chunk(ch)
