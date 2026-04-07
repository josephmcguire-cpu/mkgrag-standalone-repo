"""Whisper / ASR segment → transcript chunk records (reuse-friendly pure helpers)."""

from __future__ import annotations

import re
from collections.abc import Callable

from mkgrag_rag.ids import make_chunk_id
from mkgrag_rag.models import DatasetName, TranscriptChunkRecord

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def rough_transcript_segments(
    full_text: str,
    duration_sec: float,
    *,
    max_chars: int = 900,
) -> list[tuple[float, float, str]]:
    """Split plain transcript text into timed segments for graph RAG (no word-level ASR).

    Uses paragraph breaks, then sentence-ish splits, merging pieces until ``max_chars``.
    Time spans are spread evenly across ``duration_sec`` (or a minimum per segment if unknown).
    """
    raw = (full_text or "").strip()
    if not raw:
        return []
    blocks = [b.strip() for b in raw.split("\n\n") if b.strip()]
    pieces: list[str] = []
    for block in blocks:
        subs = [s.strip() for s in _SENTENCE_SPLIT.split(block) if s.strip()]
        pieces.extend(subs if subs else [block])
    merged: list[str] = []
    buf = ""
    for p in pieces:
        if not buf:
            buf = p
        elif len(buf) + 1 + len(p) <= max_chars:
            buf = f"{buf} {p}"
        else:
            merged.append(buf)
            buf = p
    if buf:
        merged.append(buf)
    n = len(merged)
    dur = float(duration_sec) if duration_sec and duration_sec > 0 else max(60.0, 30.0 * n)
    step = dur / n
    out: list[tuple[float, float, str]] = []
    for i, text in enumerate(merged):
        start = i * step
        end = (i + 1) * step if i < n - 1 else dur
        out.append((start, end, text))
    return out


def segments_to_chunks(
    video_id: str,
    segments: list[tuple[float, float, str]],
    *,
    dataset: DatasetName = "small",
    embed_text: Callable[[str], list[float]],
    embedding_model_id: str | None = None,
) -> list[TranscriptChunkRecord]:
    """Build :class:`TranscriptChunkRecord` rows from (start_sec, end_sec, text) tuples.

    ``start_ms`` / ``end_ms`` for :func:`make_chunk_id` are derived from float seconds.
    """
    out: list[TranscriptChunkRecord] = []
    for start_sec, end_sec, text in segments:
        start_ms = round(start_sec * 1000)
        end_ms = round(end_sec * 1000)
        vec = embed_text(text)
        out.append(
            TranscriptChunkRecord(
                chunk_id=make_chunk_id(video_id, start_ms, end_ms),
                video_id=video_id,
                start_sec=start_sec,
                end_sec=end_sec,
                text=text,
                dataset=dataset,
                embedding=vec,
                embeddings={"transcript": vec},
                embedding_model_id=embedding_model_id,
            )
        )
    return out
