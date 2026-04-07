"""Synthetic YouTube bulk helpers and Neo4j delete."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from mkgrag_rag.synthetic_youtube_bulk import (
    SYNTHETIC_YT_VIDEO_PREFIX,
    build_synthetic_youtube_memory,
    delete_synthetic_youtube_neo4j,
)


@pytest.mark.unit
def test_delete_synthetic_youtube_neo4j_runs_cypher() -> None:
    session = MagicMock()
    session.execute_write.side_effect = lambda fn, *args: fn(session, *args)
    driver = MagicMock()
    driver.session.return_value.__enter__.return_value = session
    driver.session.return_value.__exit__.return_value = None
    delete_synthetic_youtube_neo4j(driver, dataset="catalog")
    assert session.execute_write.call_count == 1
    assert session.run.call_count == 2
    cypher0 = session.run.call_args_list[0][0][0].lower()
    assert "transcriptchunk" in cypher0
    assert session.run.call_args_list[0][1]["pfx"] == SYNTHETIC_YT_VIDEO_PREFIX


@pytest.mark.unit
def test_delete_synthetic_youtube_neo4j_swallows_errors() -> None:
    driver = MagicMock()
    driver.session.side_effect = RuntimeError("neo4j unavailable")
    delete_synthetic_youtube_neo4j(driver)


@pytest.mark.unit
def test_build_synthetic_youtube_memory_rejects_zero_count() -> None:
    import random

    with pytest.raises(ValueError, match="count must be"):
        build_synthetic_youtube_memory(0, rng=random.Random(0))


@pytest.mark.unit
def test_build_synthetic_youtube_memory_sequential_ids_with_offset() -> None:
    import random

    rng = random.Random(0)
    mem = build_synthetic_youtube_memory(
        1,
        rng=rng,
        dataset="catalog",
        embedding_dim=8,
        sequential_ids=True,
        id_offset=4,
    )
    vid = next(iter(mem.state.videos.keys()))
    assert "v0000004" in vid


@pytest.mark.unit
def test_build_synthetic_youtube_memory_non_sequential_ids() -> None:
    import random

    rng = random.Random(0)
    mem = build_synthetic_youtube_memory(1, rng=rng, dataset="catalog", embedding_dim=8, sequential_ids=False)
    vid = next(iter(mem.state.videos.keys()))
    assert vid.startswith(SYNTHETIC_YT_VIDEO_PREFIX) and len(vid) > len(SYNTHETIC_YT_VIDEO_PREFIX) + 4


@pytest.mark.unit
def test_build_synthetic_youtube_memory_creates_videos() -> None:
    import random

    rng = random.Random(0)
    mem = build_synthetic_youtube_memory(2, rng=rng, dataset="catalog", embedding_dim=8)
    assert len(mem.state.videos) == 2
    assert any(v.video_id.startswith(SYNTHETIC_YT_VIDEO_PREFIX) for v in mem.state.videos.values())
