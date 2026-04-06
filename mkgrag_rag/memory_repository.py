"""In-memory graph + vector search (CI / default PoC backend)."""

from __future__ import annotations

from typing import Any, Protocol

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
from mkgrag_rag.scoring import collect_hits_from_ranked, rank_chunks_for_query
from mkgrag_rag.state import GraphRagState


def ego_graph_from_state(state: GraphRagState, chunk_id: str, hop_limit: int) -> GraphSubgraph:
    """Build vis-network subgraph from a (possibly filtered) :class:`GraphRagState`."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen: set[str] = set()

    def node_id(kind: str, key: str) -> str:
        return f"{kind}:{key}"

    def add_node(kind: str, key: str, label: str, group: str, extra: dict[str, Any] | None = None) -> str:
        nid = node_id(kind, key)
        if nid in seen:
            return nid
        seen.add(nid)
        row: dict[str, Any] = {"id": nid, "label": label, "group": group}
        if extra:
            row.update(extra)
        nodes.append(row)
        return nid

    ch = state.chunks.get(chunk_id)
    if not ch:
        return GraphSubgraph(nodes=[], edges=[])

    v = state.videos.get(ch.video_id)
    vid_n = add_node("Video", ch.video_id, v.title if v else ch.video_id, "video", {"video_id": ch.video_id})
    ch_n = add_node(
        "TranscriptChunk",
        chunk_id,
        f"{ch.start_sec:.1f}s-{ch.end_sec:.1f}s",
        "chunk",
        {"chunk_id": chunk_id, "start_sec": ch.start_sec, "end_sec": ch.end_sec},
    )
    edges.append({"from": vid_n, "to": ch_n, "label": "HAS_CHUNK"})

    if v and v.channel_id:
        c = state.channels.get(v.channel_id)
        c_n = add_node("Channel", v.channel_id, c.title if c else v.channel_id, "channel")
        edges.append({"from": vid_n, "to": c_n, "label": "FROM_CHANNEL"})

    for eid in state.chunk_entities.get(chunk_id, ()):
        ent = state.entities.get(eid)
        label = ent.canonical_name if ent else eid
        en = add_node("Entity", eid, label, ent.kind if ent else "topic", {"entity_id": eid})
        edges.append({"from": ch_n, "to": en, "label": "MENTIONS"})

    if hop_limit >= 2 and v:
        for oid in state.video_chunks.get(ch.video_id, [])[:12]:
            if oid == chunk_id:
                continue
            other = state.chunks.get(oid)
            if not other:
                continue
            o_n = add_node(
                "TranscriptChunk",
                oid,
                f"{other.start_sec:.1f}s-{other.end_sec:.1f}s",
                "chunk",
                {"chunk_id": oid, "start_sec": other.start_sec, "end_sec": other.end_sec},
            )
            edges.append({"from": vid_n, "to": o_n, "label": "HAS_CHUNK"})

    return GraphSubgraph(nodes=nodes, edges=edges)


class GraphRagRepository(Protocol):
    """Search and subgraph over transcript chunks + entities."""

    def search(
        self,
        request: GraphRagSearchRequest,
        query_embedding: list[float],
    ) -> GraphRagSearchResponse:
        """Rank chunks using ``query_embedding`` and return hits / optional subgraph."""
        ...

    def subgraph_for_chunk(
        self,
        chunk_id: str,
        hop_limit: int,
        *,
        dataset: DatasetName = "small",
    ) -> GraphSubgraph:
        """Ego graph around one chunk (vis-network JSON)."""
        ...

    def replace_state(self, state: GraphRagState) -> None:
        """Replace backing state (tests / reload)."""
        ...


class MemoryGraphRagRepository:
    """Keeps chunks, videos, entities, and MENTIONS-style links in process memory."""

    def __init__(self) -> None:
        self._state = GraphRagState()

    @property
    def state(self) -> GraphRagState:
        return self._state

    def replace_state(self, state: GraphRagState) -> None:
        self._state = state

    def upsert_channel(self, ch: ChannelRecord) -> None:
        self._state.channels[ch.channel_id] = ch

    def upsert_video(self, v: VideoRecord) -> None:
        self._state.videos[v.video_id] = v
        self._state.video_chunks.setdefault(v.video_id, [])

    def upsert_entity(self, e: EntityRecord) -> None:
        self._state.entities[e.entity_id] = e

    def upsert_chunk(self, chunk: TranscriptChunkRecord) -> None:
        self._state.chunks[chunk.chunk_id] = chunk
        lst = self._state.video_chunks.setdefault(chunk.video_id, [])
        if chunk.chunk_id not in lst:
            lst.append(chunk.chunk_id)
        self._state.chunk_entities.setdefault(chunk.chunk_id, set())

    def add_mention(self, chunk_id: str, entity_id: str) -> None:
        self._state.chunk_entities.setdefault(chunk_id, set()).add(entity_id)

    def search(
        self,
        request: GraphRagSearchRequest,
        query_embedding: list[float],
    ) -> GraphRagSearchResponse:
        ranked = rank_chunks_for_query(query_embedding, request, self._state)
        hits = collect_hits_from_ranked(ranked, self._state)
        subgraph = self._build_subgraph_for_hits(hits, request) if request.include_subgraph else None
        return GraphRagSearchResponse(hits=hits, subgraph=subgraph, answer=None, debug=None)

    def subgraph_for_chunk(
        self,
        chunk_id: str,
        hop_limit: int,
        *,
        dataset: DatasetName = "small",
    ) -> GraphSubgraph:
        st = filter_state_by_dataset(self._state, dataset)
        return ego_graph_from_state(st, chunk_id, hop_limit)

    def _build_subgraph_for_hits(self, hits, request: GraphRagSearchRequest) -> GraphSubgraph:
        if not hits:
            return GraphSubgraph(nodes=[], edges=[])
        return self.subgraph_for_chunk(hits[0].chunk_id, request.hop_limit, dataset=request.dataset)

    def purge_video_dataset(self, video_id: str, dataset: DatasetName) -> None:
        """Remove chunks (and video_chunks index entries) for one video + dataset (re-ingest)."""
        to_del = [cid for cid, ch in self._state.chunks.items() if ch.video_id == video_id and ch.dataset == dataset]
        for cid in to_del:
            del self._state.chunks[cid]
            self._state.chunk_entities.pop(cid, None)
        vc = self._state.video_chunks.get(video_id)
        if vc:
            self._state.video_chunks[video_id] = [c for c in vc if c not in to_del]
        v = self._state.videos.get(video_id)
        if v and v.dataset == dataset:
            del self._state.videos[video_id]
            self._state.video_chunks.pop(video_id, None)


def filter_state_by_dataset(state: GraphRagState, dataset: DatasetName) -> GraphRagState:
    """Return a shallow copy restricted to one dataset (Arcade hydration)."""
    out = GraphRagState()
    for cid, ch in state.chunks.items():
        if ch.dataset == dataset:
            out.chunks[cid] = ch
    for vid, v in state.videos.items():
        if v.dataset == dataset:
            out.videos[vid] = v
    out.channels = dict(state.channels)
    out.entities = dict(state.entities)
    for cid, ch in out.chunks.items():
        out.chunk_entities[cid] = set(state.chunk_entities.get(cid, ()))
        out.video_chunks.setdefault(ch.video_id, [])
    for vid, cids in state.video_chunks.items():
        out.video_chunks[vid] = [c for c in cids if c in out.chunks]
    return out
