"""Pydantic DTOs for graph RAG API and persistence."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DatasetName = Literal["small", "medium", "large", "catalog"]
EntityKind = Literal["person", "topic", "location", "franchise"]


class TranscriptChunkRecord(BaseModel):
    """Time-bounded transcript slice with optional embedding (stored in DB / memory)."""

    chunk_id: str
    video_id: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(ge=0)
    text: str
    dataset: DatasetName = "small"
    embedding: list[float] | None = None
    embedding_model_id: str | None = None
    embedding_version: str | None = None


class EntityRecord(BaseModel):
    """Normalized knowledge-graph entity (hero, topic, franchise, …)."""

    entity_id: str
    kind: EntityKind
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)


class VideoRecord(BaseModel):
    """Video metadata aligned with ingest / catalog."""

    video_id: str
    title: str
    description: str = ""
    channel_id: str = ""
    duration_sec: float = Field(ge=0, default=0)
    dataset: DatasetName = "small"
    webpage_url: str = ""


class ChannelRecord(BaseModel):
    """YouTube-style channel vertex."""

    channel_id: str
    title: str = ""


class GraphRagSearchRequest(BaseModel):
    """POST /graph-rag/search body."""

    query: str
    top_k: int = Field(default=8, ge=1, le=64)
    hop_limit: int = Field(default=2, ge=0, le=4)
    dataset: DatasetName = "small"
    entity_filters: list[str] = Field(default_factory=list)
    include_subgraph: bool = False
    include_llm_answer: bool = False


class SegmentHit(BaseModel):
    """Single ranked transcript segment."""

    chunk_id: str
    video_id: str
    start_sec: float
    end_sec: float
    text_snippet: str
    score: float
    vector_distance: float
    graph_boost: float = 0.0
    webpage_url: str = ""


class GraphSubgraph(BaseModel):
    """vis-network friendly payload (nodes/edges as lists of dicts)."""

    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]


class GraphRagSearchResponse(BaseModel):
    """Search outcome + optional subgraph and LLM summary."""

    hits: list[SegmentHit]
    subgraph: GraphSubgraph | None = None
    answer: str | None = None
    debug: dict[str, Any] | None = None


class EntityMentionLink(BaseModel):
    """LLM / rules output: chunk ↔ entity."""

    chunk_id: str
    entity_id: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
