"""Pydantic DTOs for graph RAG API and persistence."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DatasetName = Literal["small", "medium", "large", "catalog"]
EntityKind = Literal["person", "topic", "location", "franchise"]

# Keys match :attr:`TranscriptChunkRecord.embeddings` and OpenAPI enum.
EmbeddingMode = Literal["transcript", "metadata", "full"]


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
    #: Per-mode dense vectors (transcript / metadata / full). Neo4j may only persist ``embedding`` (transcript).
    embeddings: dict[str, list[float]] = Field(default_factory=dict)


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
    """POST /graph-rag/search JSON body."""

    query: str = Field(description="Natural-language search text (embedded with the configured FastEmbed model).")
    top_k: int = Field(default=8, ge=1, le=64, description="Maximum hits to return.")
    dataset: DatasetName = Field(
        default="small",
        description="Logical partition: small | medium | large | catalog.",
    )
    entity_filters: list[str] = Field(
        default_factory=list,
        description="If non-empty, only chunks mentioning these ``entity_id`` values are ranked.",
    )
    include_llm_answer: bool = Field(
        default=False,
        description="If true and there are hits, call Ollama (``OLLAMA_BASE_URL``) and set ``answer``.",
    )
    embedding_mode: EmbeddingMode = Field(
        default="transcript",
        description=(
            "Which text is embedded for retrieval. Missing vectors for this mode are computed "
            "synchronously before search (see ``chunks_embedded``, ``embedding_prepare_seconds``)."
        ),
    )


class SegmentHit(BaseModel):
    """One ranked transcript segment in search results."""

    chunk_id: str = Field(description="Stable chunk identifier.")
    video_id: str = Field(description="Owning video identifier.")
    start_sec: float
    end_sec: float
    text_snippet: str = Field(description="Short excerpt used for display and optional LLM context.")
    score: float = Field(description="Combined relevance score (higher is better).")
    vector_distance: float = Field(description="Distance in embedding space for the active embedding mode.")
    graph_boost: float = Field(default=0.0, description="Optional graph-derived boost term.")
    webpage_url: str = Field(default="", description="Canonical URL when known (e.g. catalog ingest).")


class GraphSubgraph(BaseModel):
    """Visualization-friendly graph (e.g. React Flow / vis): loose node and edge dicts."""

    nodes: list[dict[str, Any]] = Field(description="Nodes with at least ``id``, ``label``, ``group`` when applicable.")
    edges: list[dict[str, Any]] = Field(description="Edges with ``source`` / ``target`` (and optional metadata).")


class GraphRagSearchResponse(BaseModel):
    """Search outcome: ranked hits plus optional LLM text and embedding-prep metadata.

    Graph visualization uses Neo4j Bolt from the Next.js app (``/api/graph/bolt-*``), not this response.
    """

    hits: list[SegmentHit]
    answer: str | None = Field(default=None, description="Ollama summary when ``include_llm_answer`` was true.")
    debug: dict[str, Any] | None = Field(default=None, description="Reserved for diagnostic payloads.")
    embedding_mode: EmbeddingMode | None = Field(
        default=None,
        description="Echo of the embedding mode used for this response.",
    )
    embedding_prepare_seconds: float | None = Field(
        default=None,
        description="Seconds spent computing missing vectors for ``embedding_mode`` (0 if none).",
    )
    chunks_embedded: int | None = Field(
        default=None,
        description="Count of chunks that received a new vector in this request.",
    )


class EntityMentionLink(BaseModel):
    """LLM / rules output: chunk ↔ entity."""

    chunk_id: str
    entity_id: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
