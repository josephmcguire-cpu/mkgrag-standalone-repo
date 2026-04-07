"""Synthetic YouTube-shaped bulk corpus (no real platform data; demo-only)."""

from __future__ import annotations

import random
import uuid
from contextlib import suppress

from mkgrag_rag.ids import make_chunk_id
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import (
    ChannelRecord,
    DatasetName,
    EntityRecord,
    TranscriptChunkRecord,
    VideoRecord,
)
from mkgrag_rag.seed import stable_fake_embedding

# All bulk synthetic videos use this id prefix so `seed` can wipe them without touching other catalog rows.
SYNTHETIC_YT_VIDEO_PREFIX = "synthetic:yt:"

_TITLE_ADJECTIVES = (
    "Quick",
    "Ultimate",
    "Hidden",
    "Epic",
    "Beginner",
    "Advanced",
    "Live",
    "Studio",
    "Field",
    "Retro",
    "Modern",
    "Silent",
    "Slow",
    "Fast",
)

_TITLE_TOPICS = (
    "B-Roll Ideas",
    "Trailer Pacing",
    "Sound Design Notes",
    "Color Grading Walkthrough",
    "Location Scout Log",
    "Interview Framing",
    "Drone Coverage",
    "Handheld Energy",
    "Montage Rhythm",
    "Title Card Concepts",
    "Foley Session",
    "ADR Pickups",
)

_ENTITY_POOL: tuple[EntityRecord, ...] = (
    EntityRecord(
        entity_id="synthetic:bulk:entity:trailer",
        kind="topic",
        canonical_name="Trailer Cut",
        aliases=["trailer", "teaser"],
    ),
    EntityRecord(
        entity_id="synthetic:bulk:entity:broll",
        kind="topic",
        canonical_name="B-Roll Library",
        aliases=["b-roll", "broll"],
    ),
    EntityRecord(
        entity_id="synthetic:bulk:entity:night",
        kind="location",
        canonical_name="Night Exterior",
        aliases=["night shoot", "night exterior"],
    ),
    EntityRecord(
        entity_id="synthetic:bulk:entity:interview",
        kind="topic",
        canonical_name="Talking Head",
        aliases=["interview", "talking head"],
    ),
)


def _chunk(
    video_id: str,
    start_ms: int,
    end_ms: int,
    text: str,
    dataset: DatasetName,
    embedding_dim: int,
) -> TranscriptChunkRecord:
    vec = stable_fake_embedding(text, embedding_dim)
    return TranscriptChunkRecord(
        chunk_id=make_chunk_id(video_id, start_ms, end_ms),
        video_id=video_id,
        start_sec=start_ms / 1000.0,
        end_sec=end_ms / 1000.0,
        text=text,
        dataset=dataset,
        embedding=vec,
        embeddings={"transcript": vec},
        embedding_model_id="synthetic-stable-hash",
    )


def build_synthetic_youtube_memory(
    count: int,
    *,
    rng: random.Random,
    dataset: DatasetName = "catalog",
    embedding_dim: int = 384,
    sequential_ids: bool = False,
    id_offset: int = 0,
) -> MemoryGraphRagRepository:
    """Build in-memory graph with ``count`` fake YouTube-style videos and transcript chunks."""
    if count < 1:
        raise ValueError("count must be >= 1")
    repo = MemoryGraphRagRepository()
    for ent in _ENTITY_POOL:
        repo.upsert_entity(ent)

    n_channels = max(1, min(count, 1 + count // 50))
    channel_ids = [f"synthetic:yt:ch:{i:04d}" for i in range(n_channels)]
    for cid in channel_ids:
        repo.upsert_channel(
            ChannelRecord(
                channel_id=cid,
                title=f"Synthetic Channel {cid.split(':')[-1]}",
            )
        )

    for i in range(count):
        if sequential_ids:
            video_id = f"{SYNTHETIC_YT_VIDEO_PREFIX}v{(id_offset + i):07d}"
        else:
            video_id = f"{SYNTHETIC_YT_VIDEO_PREFIX}{uuid.uuid4().hex[:14]}"
        ch_id = rng.choice(channel_ids)
        title = f"{rng.choice(_TITLE_ADJECTIVES)} {rng.choice(_TITLE_TOPICS)} #{i + 1}"
        desc = (
            "Synthetic YouTube-shaped metadata for Graph RAG demos only. Not affiliated with any real channel or video."
        )
        n_segments = rng.randint(2, 5)
        t_cursor = 0
        segments: list[tuple[int, int, str]] = []
        for _s in range(n_segments):
            span_ms = rng.randint(3000, 14000)
            start_ms = t_cursor
            end_ms = t_cursor + span_ms
            t_cursor = end_ms + rng.randint(0, 500)
            line = (
                f"Segment describes a synthetic edit beat for video {i + 1}: "
                f"{rng.choice(_TITLE_TOPICS).lower()} with {rng.choice(_TITLE_ADJECTIVES).lower()} pacing."
            )
            segments.append((start_ms, end_ms, line))

        duration_sec = segments[-1][1] / 1000.0
        repo.upsert_video(
            VideoRecord(
                video_id=video_id,
                title=title,
                description=desc,
                channel_id=ch_id,
                duration_sec=duration_sec,
                dataset=dataset,
                webpage_url=f"https://example.invalid/watch?v={video_id.replace(':', '_')}",
            )
        )
        for start_ms, end_ms, text in segments:
            c = _chunk(video_id, start_ms, end_ms, text, dataset, embedding_dim)
            repo.upsert_chunk(c)
            if rng.random() < 0.45:
                repo.add_mention(c.chunk_id, rng.choice(_ENTITY_POOL).entity_id)

    return repo


def _delete_synthetic_youtube_tx(tx: object, ds: str, pfx: str) -> None:
    tx.run(  # type: ignore[attr-defined]
        "MATCH (c:TranscriptChunk) WHERE c.dataset = $ds AND c.video_id STARTS WITH $pfx DETACH DELETE c",
        ds=ds,
        pfx=pfx,
    )
    tx.run(  # type: ignore[attr-defined]
        "MATCH (v:Video) WHERE v.dataset = $ds AND v.video_id STARTS WITH $pfx DETACH DELETE v",
        ds=ds,
        pfx=pfx,
    )


def delete_synthetic_youtube_neo4j(
    driver: object,
    *,
    database: str = "neo4j",
    dataset: DatasetName = "catalog",
) -> None:
    """Remove TranscriptChunk + Video rows created by this bulk seeder (prefix + dataset)."""
    pfx = SYNTHETIC_YT_VIDEO_PREFIX
    ds: str = dataset
    with suppress(Exception), driver.session(database=database) as session:  # type: ignore[attr-defined]
        session.execute_write(_delete_synthetic_youtube_tx, ds, pfx)
