"""Neo4jGraphRagRepository with fakes (no live Neo4j).

Uses lightweight session/driver stand-ins to cover hydration, superhero auto-seed, push failures,
``write_memory_to_neo4j``, ``upsert_catalog_asset``, and dataset filtering—mirroring production
Bolt usage without starting a server.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.models import GraphRagSearchRequest, TranscriptChunkRecord, VideoRecord
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository, apply_neo4j_schema_constraints
from mkgrag_rag.seed import stable_fake_embedding


class _Rec:
    def __init__(self, props: dict[str, Any]) -> None:
        self._props = props

    def get(self, key: str) -> Any:
        if key == "props":
            return self._props
        return None


class _FakeResult:
    def __init__(self, rows: list[_Rec]) -> None:
        self._rows = rows

    def __iter__(self) -> Any:
        return iter(self._rows)


class _FakeTx:
    def __init__(self, session: _FakeSession) -> None:
        self._session = session

    def run(self, cypher: str, **params: Any) -> _FakeResult:
        return self._session.run(cypher, **params)


class _FakeSession:
    def __init__(self, chunk_rows: list[dict], video_rows: list[dict], entity_rows: list[dict]) -> None:
        self.chunk_rows = chunk_rows
        self.video_rows = video_rows
        self.entity_rows = entity_rows

    def run(self, cypher: str, **params: Any) -> _FakeResult:
        c = cypher.lower().replace("\n", " ")
        if "transcriptchunk" in c and "props" in c and "$ds" in c:
            return _FakeResult([_Rec(dict(r)) for r in self.chunk_rows])
        if "video" in c and "transcriptchunk" not in c and "props" in c and "$ds" in c:
            return _FakeResult([_Rec(dict(r)) for r in self.video_rows])
        if "entity" in c and "props" in c:
            return _FakeResult([_Rec(dict(r)) for r in self.entity_rows])
        return _FakeResult([])

    def execute_read(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        return fn(_FakeTx(self), *args, **kwargs)

    def execute_write(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        return fn(_FakeTx(self), *args, **kwargs)

    def close(self) -> None:
        pass

    def __enter__(self) -> _FakeSession:
        return self

    def __exit__(self, *a: object) -> None:
        return None


class _FakeDriver:
    def __init__(self, chunk_rows: list[dict], video_rows: list[dict], entity_rows: list[dict]) -> None:
        self._chunk_rows = chunk_rows
        self._video_rows = video_rows
        self._entity_rows = entity_rows
        self.closed = False

    def session(self, database: str | None = None) -> _FakeSession:
        return _FakeSession(self._chunk_rows, self._video_rows, self._entity_rows)

    def close(self) -> None:
        self.closed = True


@pytest.mark.unit
def test_neo4j_repo_verify_connectivity_delegates_to_driver() -> None:
    drv = MagicMock()
    repo = Neo4jGraphRagRepository(drv, auto_seed_if_empty=False)  # type: ignore[arg-type]
    repo.verify_connectivity()
    drv.verify_connectivity.assert_called_once()


@pytest.mark.unit
def test_neo4j_repo_search_seeds_when_empty() -> None:
    drv = _FakeDriver([], [], [])
    repo = Neo4jGraphRagRepository(drv, embedding_dim=16, auto_seed_if_empty=True)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=4)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits
    repo.close()
    assert drv.closed


@pytest.mark.unit
def test_neo4j_repo_search_uses_remote_rows() -> None:
    emb = list(stable_fake_embedding("metal suit flying hero test", 16))
    drv = _FakeDriver(
        [
            {
                "chunk_id": "c1",
                "video_id": "v1",
                "start_sec": 0.0,
                "end_sec": 1.0,
                "text": "metal suit flying hero test",
                "embedding": emb,
                "mention_entities": [],
                "dataset": "small",
            }
        ],
        [
            {
                "video_id": "v1",
                "title": "T",
                "description": "",
                "channel_id": "",
                "duration_sec": 10.0,
                "dataset": "small",
                "webpage_url": "",
            }
        ],
        [],
    )
    repo = Neo4jGraphRagRepository(drv, embedding_dim=16, auto_seed_if_empty=False)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=2)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits and out.hits[0].chunk_id == "c1"
    repo.close()


@pytest.mark.unit
def test_neo4j_repo_no_auto_seed_empty() -> None:
    drv = _FakeDriver([], [], [])
    repo = Neo4jGraphRagRepository(drv, embedding_dim=8, auto_seed_if_empty=False)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="x", dataset="small", top_k=2)
    out = repo.search(req, [0.1] * 8)
    assert out.hits == []
    repo.close()


@pytest.mark.unit
def test_neo4j_hydrate_session_error_auto_seed_off() -> None:
    driver = MagicMock()
    driver.session.side_effect = OSError("down")
    repo = Neo4jGraphRagRepository(driver, auto_seed_if_empty=False)  # type: ignore[arg-type]
    out = repo.search(GraphRagSearchRequest(query="x", dataset="small", top_k=2), [0.1] * 8)
    assert out.hits == []
    repo.close()


@pytest.mark.unit
def test_neo4j_hydrate_session_error_auto_seed_on() -> None:
    driver = MagicMock()
    driver.session.side_effect = OSError("down")
    repo = Neo4jGraphRagRepository(driver, embedding_dim=16, auto_seed_if_empty=True)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=4)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits
    repo.close()


class _PushFailCtx:
    _n = 0

    def __enter__(self) -> Any:
        _PushFailCtx._n += 1
        if _PushFailCtx._n == 1:
            return _FakeSession([], [], [])
        raise OSError("push failed")

    def __exit__(self, *a: object) -> None:
        return None


class _PushFailDriver:
    def session(self, database: str | None = None) -> _PushFailCtx:
        return _PushFailCtx()

    def close(self) -> None:
        pass


@pytest.mark.unit
def test_neo4j_push_seed_session_error_still_loads_memory() -> None:
    _PushFailCtx._n = 0
    repo = Neo4jGraphRagRepository(_PushFailDriver(), embedding_dim=16, auto_seed_if_empty=True)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="metal suit flying hero", dataset="small", top_k=4)
    out = repo.search(req, stable_fake_embedding("metal suit flying hero", 16))
    assert out.hits
    repo.close()


@pytest.mark.unit
def test_neo4j_repo_state_replace_close_and_write() -> None:
    drv = _FakeDriver([], [], [])
    repo = Neo4jGraphRagRepository(drv, auto_seed_if_empty=False)  # type: ignore[arg-type]
    assert repo.state.chunks == {}
    repo.replace_state(repo.state)
    repo.write_memory_to_neo4j("small")
    repo.close()
    assert drv.closed


@pytest.mark.unit
def test_neo4j_ensure_embeddings_and_subgraph_delegate() -> None:
    drv = _FakeDriver([], [], [])
    repo = Neo4jGraphRagRepository(drv, embedding_dim=16, auto_seed_if_empty=True)  # type: ignore[arg-type]
    req = GraphRagSearchRequest(query="q", dataset="small", top_k=2)

    def embed_batch(texts: list[str]) -> list[list[float]]:
        return [stable_fake_embedding(t, 16) for t in texts]

    n, _ = repo.ensure_search_embeddings(req, embed_batch, model_id="m")
    assert n >= 0
    cid = next(iter(repo.state.chunks))
    sg = repo.subgraph_for_chunk(cid, 1, dataset="small")
    assert sg.nodes
    repo.close()


@pytest.mark.unit
def test_neo4j_push_seed_skips_other_dataset_vertices() -> None:
    mem = MemoryGraphRagRepository()
    mem.upsert_video(VideoRecord(video_id="vl", title="L", dataset="large"))
    mem.upsert_chunk(
        TranscriptChunkRecord(
            chunk_id="l" * 8,
            video_id="vl",
            start_sec=0,
            end_sec=1,
            text="L",
            dataset="large",
        )
    )
    mem.upsert_video(VideoRecord(video_id="vs", title="S", dataset="small"))
    mem.upsert_chunk(
        TranscriptChunkRecord(
            chunk_id="s" * 8,
            video_id="vs",
            start_sec=0,
            end_sec=1,
            text="S",
            dataset="small",
        )
    )
    sess = MagicMock()
    repo = Neo4jGraphRagRepository(_FakeDriver([], [], []), auto_seed_if_empty=False)  # type: ignore[arg-type]
    repo.replace_state(mem.state)
    repo._push_seed_to_neo4j(sess, mem, "small")
    video_calls = [c for c in sess.run.call_args_list if "Video" in str(c[0][0])]
    assert len(video_calls) == 1
    assert video_calls[0][1]["video_id"] == "vs"


def _session_tx_bridge(session: MagicMock) -> None:
    session.execute_write.side_effect = lambda fn, *args, **kwargs: fn(session, *args, **kwargs)
    session.execute_read.side_effect = lambda fn, *args, **kwargs: fn(session, *args, **kwargs)


@pytest.mark.unit
def test_apply_neo4j_schema_constraints_runs_once() -> None:
    session = MagicMock()
    _session_tx_bridge(session)
    driver = MagicMock()
    cm = MagicMock()
    cm.__enter__.return_value = session
    cm.__exit__.return_value = None
    driver.session.return_value = cm
    apply_neo4j_schema_constraints(driver, database="neo4j")
    assert session.execute_write.call_count == 1
    assert session.run.call_count == 4


@pytest.mark.unit
def test_neo4j_upsert_catalog_skips_chunk_wrong_dataset() -> None:
    session = MagicMock()
    _session_tx_bridge(session)
    driver = MagicMock()
    cm = MagicMock()
    cm.__enter__.return_value = session
    cm.__exit__.return_value = None
    driver.session.return_value = cm
    repo = Neo4jGraphRagRepository(driver, auto_seed_if_empty=False)  # type: ignore[arg-type]
    v = VideoRecord(video_id="cat:v2", title="T", dataset="catalog")
    c_small = TranscriptChunkRecord(
        chunk_id="aaaaaaaa",
        video_id="cat:v2",
        start_sec=0,
        end_sec=1,
        text="skip",
        dataset="small",
    )
    c_cat = TranscriptChunkRecord(
        chunk_id="bbbbbbbb",
        video_id="cat:v2",
        start_sec=0,
        end_sec=1,
        text="keep",
        dataset="catalog",
    )
    repo.upsert_catalog_asset(v, [c_small, c_cat], dataset="catalog")
    chunk_merges = [
        c for c in session.run.call_args_list if "TranscriptChunk" in str(c[0][0]) and "MERGE" in str(c[0][0])
    ]
    assert len(chunk_merges) == 1
    repo.close()


@pytest.mark.unit
def test_neo4j_upsert_catalog_asset_runs_cypher() -> None:
    session = MagicMock()
    _session_tx_bridge(session)
    driver = MagicMock()
    cm = MagicMock()
    cm.__enter__.return_value = session
    cm.__exit__.return_value = None
    driver.session.return_value = cm
    repo = Neo4jGraphRagRepository(driver, auto_seed_if_empty=False)  # type: ignore[arg-type]
    v = VideoRecord(video_id="cat:v1", title="T", dataset="catalog")
    c = TranscriptChunkRecord(
        chunk_id="cccccccc",
        video_id="cat:v1",
        start_sec=0,
        end_sec=1,
        text="hi",
        dataset="catalog",
    )
    repo.upsert_catalog_asset(v, [c], dataset="catalog")
    assert session.run.call_count >= 5
    repo.close()
