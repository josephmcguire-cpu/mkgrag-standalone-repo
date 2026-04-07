"""Shared in-memory graph state for search and subgraph expansion."""

from __future__ import annotations

from dataclasses import dataclass, field

from mkgrag_rag.models import (
    ChannelRecord,
    EntityRecord,
    TranscriptChunkRecord,
    VideoRecord,
)


@dataclass
class GraphRagState:
    """Vertices and adjacency for in-memory and Neo4j-hydrated backends."""

    chunks: dict[str, TranscriptChunkRecord] = field(default_factory=dict)
    videos: dict[str, VideoRecord] = field(default_factory=dict)
    channels: dict[str, ChannelRecord] = field(default_factory=dict)
    entities: dict[str, EntityRecord] = field(default_factory=dict)
    chunk_entities: dict[str, set[str]] = field(default_factory=dict)
    video_chunks: dict[str, list[str]] = field(default_factory=dict)
