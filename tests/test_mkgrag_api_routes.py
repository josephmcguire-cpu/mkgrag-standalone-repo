"""HTTP routes and helpers (``mkgrag_api.routes``).

Search, health, and optional LLM paths use a ``MemoryGraphRagRepository`` fixture by default.

``POST /graph-rag/seed-demo`` is covered for the **memory** backend (reload in-memory corpus) and for
**neo4j** with a mocked Bolt driver (``Neo4jGraphRagRepository``), plus rejection when
``MKGRAG_BACKEND=neo4j`` but the injected repo is not a ``Neo4jGraphRagRepository``.
"""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from mkgrag_api import routes as routes_mod
from mkgrag_api import state as api_state
from mkgrag_api.main import app
from mkgrag_api.routes import graph_rag_repo_dep
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.seed import load_superhero_synthetic_corpus, stable_fake_embedding


@pytest.fixture
def small_repo() -> MemoryGraphRagRepository:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(
        repo,
        dataset="small",
        embedding_dim=8,
        embed=lambda t: stable_fake_embedding(t, 8),
    )
    return repo


@pytest.fixture
def client(small_repo: MemoryGraphRagRepository, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    api_state.reset_graph_rag_repo()
    reset_settings_cache()
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            ollama_base_url="",
            whisper_base_url="",
        ),
    )
    monkeypatch.setattr(
        "mkgrag_api.state.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            mkgrag_auto_seed_memory=False,
            ollama_base_url="",
            whisper_base_url="",
        ),
    )

    def fake_embed_query(q: str, settings: Settings) -> list[float]:
        return stable_fake_embedding(q, settings.embedding_dim)

    def fake_embed_texts(texts: list[str], settings: Settings) -> list[list[float]]:
        return [stable_fake_embedding(t, settings.embedding_dim) for t in texts]

    monkeypatch.setattr("mkgrag_api.routes._embeddings.embed_query", fake_embed_query)
    monkeypatch.setattr("mkgrag_api.routes._embeddings.embed_texts", fake_embed_texts)

    app.dependency_overrides[graph_rag_repo_dep] = lambda: small_repo
    yield TestClient(app)
    app.dependency_overrides.clear()
    api_state.reset_graph_rag_repo()
    reset_settings_cache()


@pytest.mark.unit
def test_graph_rag_health(client: TestClient) -> None:
    r = client.get("/graph-rag/health")
    assert r.status_code == 200
    data = r.json()
    assert data["backend"] == "memory"
    assert data["dataset_default"] == "small"
    assert data["chunk_count"] > 0
    assert data["ollama"]["configured"] is False
    assert data["whisper"]["configured"] is False


@pytest.mark.unit
def test_graph_rag_health_ollama_and_whisper_probes(
    small_repo: MemoryGraphRagRepository,
    monkeypatch: pytest.MonkeyPatch,
    respx_mock: respx.MockRouter,
) -> None:
    respx_mock.get("http://ollama.h/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "llama3:latest"}]}),
    )
    respx_mock.get("http://whisper.h/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    reset_settings_cache()
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            ollama_base_url="http://ollama.h",
            ollama_model="llama3",
            whisper_base_url="http://whisper.h",
            whisper_health_path="/health",
        ),
    )
    monkeypatch.setattr(
        "mkgrag_api.state.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            mkgrag_default_dataset="small",
            embedding_dim=8,
            mkgrag_auto_seed_memory=False,
        ),
    )

    def fake_embed_query(q: str, settings_obj: Settings) -> list[float]:
        return stable_fake_embedding(q, settings_obj.embedding_dim)

    monkeypatch.setattr("mkgrag_api.routes._embeddings.embed_query", fake_embed_query)
    monkeypatch.setattr(
        "mkgrag_api.routes._embeddings.embed_texts",
        lambda texts, s: [stable_fake_embedding(t, s.embedding_dim) for t in texts],
    )
    app.dependency_overrides[graph_rag_repo_dep] = lambda: small_repo
    try:
        client = TestClient(app)
        r = client.get("/graph-rag/health")
        assert r.status_code == 200
        j = r.json()
        assert j["ollama"]["reachable"] is True
        assert j["ollama"]["model_available"] is True
        assert j["whisper"]["reachable"] is True
        assert j["whisper"]["http_status"] == 200
    finally:
        app.dependency_overrides.clear()
        reset_settings_cache()


@pytest.mark.unit
def test_graph_rag_search_metadata_embedding_mode_builds_vectors(
    client: TestClient,
    small_repo: MemoryGraphRagRepository,
) -> None:
    r = client.post(
        "/graph-rag/search",
        json={
            "query": "armored flyer",
            "top_k": 4,
            "dataset": "small",
            "embedding_mode": "metadata",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["embedding_mode"] == "metadata"
    assert body["chunks_embedded"] == len(small_repo.state.chunks)
    assert body["embedding_prepare_seconds"] >= 0
    assert len(body["hits"]) >= 1


@pytest.mark.unit
def test_graph_rag_search_no_llm(client: TestClient) -> None:
    r = client.post(
        "/graph-rag/search",
        json={
            "query": "metal suit flying hero",
            "top_k": 4,
            "dataset": "small",
            "include_llm_answer": False,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["hits"]) >= 1
    assert body.get("answer") is None


@pytest.mark.unit
def test_graph_rag_seed_demo(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(mkgrag_backend="memory", embedding_dim=8),
    )
    r = client.post("/graph-rag/seed-demo", params={"dataset": "medium"})
    assert r.status_code == 200
    assert r.json()["dataset"] == "medium"
    assert r.json()["chunks"] > 0


@pytest.mark.unit
def test_seed_demo_bad_dataset_uses_small(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(mkgrag_backend="memory", embedding_dim=8),
    )
    r = client.post("/graph-rag/seed-demo", params={"dataset": "nope"})
    assert r.status_code == 200
    assert r.json()["dataset"] == "small"


@pytest.mark.unit
def test_graph_rag_seed_demo_rejects_non_memory_backend(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(mkgrag_backend="not-supported", embedding_dim=8),
    )
    r = client.post("/graph-rag/seed-demo")
    assert r.status_code == 400


@pytest.mark.unit
def test_graph_rag_seed_demo_neo4j_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository

    api_state.reset_graph_rag_repo()
    reset_settings_cache()
    session = MagicMock()
    session.execute_write.side_effect = lambda fn, *args, **kwargs: fn(session, *args, **kwargs)
    session.execute_read.side_effect = lambda fn, *args, **kwargs: fn(session, *args, **kwargs)
    driver = MagicMock()
    cm = MagicMock()
    cm.__enter__.return_value = session
    cm.__exit__.return_value = None
    driver.session.return_value = cm
    neo_repo = Neo4jGraphRagRepository(driver, auto_seed_if_empty=False)

    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(mkgrag_backend="neo4j", embedding_dim=8),
    )
    monkeypatch.setattr("mkgrag_api.routes.get_graph_rag_repo", lambda: neo_repo)

    app.dependency_overrides.clear()
    try:
        client = TestClient(app)
        r = client.post("/graph-rag/seed-demo", params={"dataset": "small"})
        assert r.status_code == 200
        assert r.json()["chunks"] > 0
        assert session.execute_write.called
    finally:
        app.dependency_overrides.clear()
        reset_settings_cache()
        api_state.reset_graph_rag_repo()


@pytest.mark.unit
def test_graph_rag_seed_demo_neo4j_rejects_memory_repo(
    small_repo: MemoryGraphRagRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(mkgrag_backend="neo4j", embedding_dim=8),
    )
    monkeypatch.setattr("mkgrag_api.routes.get_graph_rag_repo", lambda: small_repo)
    app.dependency_overrides.clear()
    try:
        client = TestClient(app)
        r = client.post("/graph-rag/seed-demo")
        assert r.status_code == 400
    finally:
        app.dependency_overrides[graph_rag_repo_dep] = lambda: small_repo


@pytest.mark.unit
def test_optional_llm_answer_no_base_url() -> None:
    async def _run() -> None:
        with patch.object(
            routes_mod,
            "get_settings",
            return_value=Settings(ollama_base_url="", whisper_base_url=""),
        ):
            out = await routes_mod._optional_llm_answer("q", ["a"])
        assert out is None

    asyncio.run(_run())


@pytest.mark.unit
def test_optional_llm_answer_no_hits_texts() -> None:
    async def _run() -> None:
        with patch.object(
            routes_mod,
            "get_settings",
            return_value=Settings(ollama_base_url="http://x", whisper_base_url=""),
        ):
            out = await routes_mod._optional_llm_answer("q", [])
        assert out is None

    asyncio.run(_run())


@pytest.mark.unit
def test_optional_llm_answer_success(respx_mock: respx.MockRouter) -> None:
    respx_mock.post("http://ollama.local/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": "  Summary here.  "}}),
    )
    settings = Settings(
        ollama_base_url="http://ollama.local",
        ollama_model="tinyllama",
        ollama_chat_num_ctx=2048,
    )

    async def _run() -> None:
        with patch.object(routes_mod, "get_settings", return_value=settings):
            out = await routes_mod._optional_llm_answer("trailer", ["hit one text", "hit two"])
        assert out == "Summary here."

    asyncio.run(_run())


@pytest.mark.unit
def test_optional_llm_answer_non_string_content(respx_mock: respx.MockRouter) -> None:
    respx_mock.post("http://ollama.local/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": None}}),
    )
    settings = Settings(ollama_base_url="http://ollama.local")

    async def _run() -> None:
        with patch.object(routes_mod, "get_settings", return_value=settings):
            out = await routes_mod._optional_llm_answer("q", ["a"])
        assert out is None

    asyncio.run(_run())


@pytest.mark.unit
def test_optional_llm_answer_http_error(respx_mock: respx.MockRouter) -> None:
    respx_mock.post("http://ollama.local/api/chat").mock(return_value=httpx.Response(500, text="no"))
    settings = Settings(ollama_base_url="http://ollama.local")

    async def _run() -> None:
        with patch.object(routes_mod, "get_settings", return_value=settings):
            out = await routes_mod._optional_llm_answer("q", ["a"])
        assert out is None

    asyncio.run(_run())


@pytest.mark.unit
def test_graph_rag_search_with_llm_branch(
    small_repo: MemoryGraphRagRepository,
    monkeypatch: pytest.MonkeyPatch,
    respx_mock: respx.MockRouter,
) -> None:
    respx_mock.post("http://ollama.local/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": "LLM out"}}),
    )
    reset_settings_cache()
    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            embedding_dim=8,
            ollama_base_url="http://ollama.local",
            ollama_model="",
            ollama_chat_num_ctx=8192,
            whisper_base_url="",
        ),
    )
    monkeypatch.setattr(
        "mkgrag_api.state.get_settings",
        lambda: Settings(mkgrag_backend="memory", embedding_dim=8, mkgrag_auto_seed_memory=False),
    )
    monkeypatch.setattr(
        "mkgrag_api.routes._embeddings.embed_query",
        lambda q, s: stable_fake_embedding(q, s.embedding_dim),
    )
    monkeypatch.setattr(
        "mkgrag_api.routes._embeddings.embed_texts",
        lambda texts, s: [stable_fake_embedding(t, s.embedding_dim) for t in texts],
    )
    app.dependency_overrides[graph_rag_repo_dep] = lambda: small_repo
    try:
        client = TestClient(app)
        r = client.post(
            "/graph-rag/search",
            json={
                "query": "metal suit",
                "top_k": 3,
                "dataset": "small",
                "include_llm_answer": True,
            },
        )
        assert r.status_code == 200
        assert r.json().get("answer") == "LLM out"
    finally:
        app.dependency_overrides.clear()
        reset_settings_cache()


@pytest.mark.unit
def test_graph_rag_health_repo_without_state(
    small_repo: MemoryGraphRagRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class NoStateRepo:
        def subgraph_for_chunk(self, *a, **k):
            raise AssertionError

        def search(self, *a, **k):
            raise AssertionError

    monkeypatch.setattr(
        "mkgrag_api.routes.get_settings",
        lambda: Settings(
            mkgrag_backend="memory",
            ollama_base_url="",
            whisper_base_url="",
        ),
    )
    app.dependency_overrides[graph_rag_repo_dep] = lambda: NoStateRepo()
    try:
        client = TestClient(app)
        r = client.get("/graph-rag/health")
        assert r.status_code == 200
        body = r.json()
        assert body["chunk_count"] == -1
        assert "ollama" in body and "whisper" in body
    finally:
        app.dependency_overrides.clear()


@pytest.mark.unit
def test_graph_rag_repo_dep_calls_get_graph_rag_repo() -> None:
    mock_repo = MagicMock()
    with patch("mkgrag_api.routes.get_graph_rag_repo", return_value=mock_repo) as m:
        assert routes_mod.graph_rag_repo_dep() is mock_repo
    m.assert_called_once_with()
