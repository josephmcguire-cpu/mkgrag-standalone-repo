"""Synthetic superhero B-roll corpus (no copyrighted transcripts; CI-safe)."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable

from mkgrag_rag.ids import make_chunk_id
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import (
    ChannelRecord,
    DatasetName,
    EntityRecord,
    TranscriptChunkRecord,
    VideoRecord,
)


def stable_fake_embedding(text: str, dim: int) -> list[float]:
    """Deterministic L2-normalized vector for tests / offline seed without FastEmbed."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    vals: list[float] = []
    i = 0
    while len(vals) < dim:
        for b in digest:
            vals.append((b / 255.0) * 2.0 - 1.0)
            if len(vals) >= dim:
                break
        digest = hashlib.sha256(digest + str(i).encode("utf-8")).digest()
        i += 1
    norm = math.sqrt(sum(x * x for x in vals))
    return [x / norm for x in vals] if norm else vals


def _chunk(
    video_id: str,
    start_ms: int,
    end_ms: int,
    text: str,
    dataset: DatasetName,
    embed: Callable[[str], list[float]],
) -> TranscriptChunkRecord:
    vec = embed(text)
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


def load_superhero_synthetic_corpus(
    repo: MemoryGraphRagRepository,
    *,
    dataset: DatasetName = "small",
    embedding_dim: int = 384,
    embed: Callable[[str], list[float]] | None = None,
) -> None:
    """Populate in-memory graph with fake heroes, topics, and transcript chunks."""
    embed_fn = embed or (lambda t: stable_fake_embedding(t, embedding_dim))

    ch_id = "fixture:ch:superhero_digest"
    repo.upsert_channel(ChannelRecord(channel_id=ch_id, title="Synthetic Superhero Digest"))

    e_metal_hero = EntityRecord(
        entity_id="entity:person:metal_suit_hero",
        kind="person",
        canonical_name="Metal Suit Flying Hero",
        aliases=["metal suit flying hero", "armored flyer"],
    )
    e_night_city = EntityRecord(
        entity_id="entity:topic:night_city_fight",
        kind="topic",
        canonical_name="Night City Fight",
        aliases=["night city fight", "rooftop chase"],
    )
    e_shield = EntityRecord(
        entity_id="entity:topic:shield_throw",
        kind="topic",
        canonical_name="Shield Throw Montage",
        aliases=["shield throw", "throwing shield"],
    )
    for e in (e_metal_hero, e_night_city, e_shield):
        repo.upsert_entity(e)

    videos: list[tuple[str, str, list[tuple[int, int, str, list[str]]]]] = [
        (
            "fixture:yt:superhero_one",
            "Synthetic Clip — Armored Hero Over the Bay",
            [
                (
                    0,
                    5000,
                    "We open on a metal suit flying hero streaking across the skyline at sunset.",
                    ["entity:person:metal_suit_hero"],
                ),
                (
                    5000,
                    12000,
                    "The narrator asks for B-roll of an armored flyer banking hard over water.",
                    ["entity:person:metal_suit_hero"],
                ),
            ],
        ),
        (
            "fixture:yt:city_fight",
            "Synthetic Clip — Alley Chase (Night City Fight)",
            [
                (
                    0,
                    8000,
                    "Rain-slick streets and a night city fight beat for trailer editors.",
                    ["entity:topic:night_city_fight"],
                ),
                (
                    8000,
                    15000,
                    "Quick montage notes: rooftop chase, sparks, tight handheld energy.",
                    ["entity:topic:night_city_fight", "entity:person:metal_suit_hero"],
                ),
            ],
        ),
        (
            "fixture:yt:shield_practice",
            "Synthetic Clip — Training Yard (Shield Throw)",
            [
                (
                    0,
                    9000,
                    "Practice drones and a shield throw sequence described for sound design.",
                    ["entity:topic:shield_throw"],
                ),
            ],
        ),
    ]

    for vid, title, segments in videos:
        repo.upsert_video(
            VideoRecord(
                video_id=vid,
                title=title,
                description="Synthetic superhero-shaped corpus for Graph RAG demos.",
                channel_id=ch_id,
                duration_sec=max(end for _, end, _, _ in segments) / 1000.0,
                dataset=dataset,
                webpage_url=f"https://example.invalid/watch?v={vid}",
            )
        )
        for start_ms, end_ms, text, ent_ids in segments:
            c = _chunk(vid, start_ms, end_ms, text, dataset, embed_fn)
            repo.upsert_chunk(c)
            for eid in ent_ids:
                repo.add_mention(c.chunk_id, eid)
