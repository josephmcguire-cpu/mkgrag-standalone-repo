"""Stable identifier helpers."""

from __future__ import annotations

import hashlib


def make_chunk_id(video_id: str, start_ms: int, end_ms: int) -> str:
    """Return a deterministic chunk id (40-char hex SHA-1).

    Args:
        video_id: External or internal video key.
        start_ms: Chunk start in milliseconds (integer).
        end_ms: Chunk end in milliseconds (integer).

    Returns:
        Hex digest string, stable across API and DB.
    """
    raw = f"{video_id}:{start_ms}:{end_ms}".encode()
    return hashlib.sha1(raw).hexdigest()
