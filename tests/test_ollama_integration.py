"""Live Ollama integration: same HTTP paths the API uses for health and search blurbs.

These tests are **skipped by default** so CI stays deterministic. URLs may come from **``.env``**
(see ``.env.example``) or the environment. To run against a local Ollama daemon::

    export MKGRAG_LIVE_OLLAMA=1
    # Optional overrides: OLLAMA_BASE_URL=http://127.0.0.1:11434 OLLAMA_MODEL=tinyllama
    uv run pytest tests/test_ollama_integration.py -v -m ollama_live

Or: ``make test-integration`` (runs ``dev-setup`` then live Ollama + Whisper tests).
"""

from __future__ import annotations

import asyncio
import os

import httpx
import pytest
from fastapi.testclient import TestClient

from mkgrag_api.graph_rag_health import build_graph_rag_health
from mkgrag_api.main import app
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_api.state import reset_graph_rag_repo
from mkgrag_rag.memory_repository import MemoryGraphRagRepository


def _live_ollama_enabled() -> bool:
    v = (os.environ.get("MKGRAG_LIVE_OLLAMA") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _require_live_ollama() -> None:
    if not _live_ollama_enabled():
        pytest.skip("Set MKGRAG_LIVE_OLLAMA=1 to run live Ollama integration tests")
    reset_settings_cache()
    base = (Settings().ollama_base_url or "").strip()
    if not base:
        pytest.skip(
            "OLLAMA_BASE_URL must be set (environment or .env in repo root) for live Ollama tests",
        )


def _await(coro):  # noqa: ANN001
    return asyncio.run(coro)


@pytest.mark.ollama_live
@pytest.mark.integration
def test_live_ollama_api_tags_reachable() -> None:
    """``GET /api/tags`` must succeed (same probe as graph-rag health)."""
    _require_live_ollama()
    settings = Settings()
    base = (settings.ollama_base_url or "").strip().rstrip("/")
    assert base, "OLLAMA_BASE_URL resolved empty after Settings()"

    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{base}/api/tags")
    r.raise_for_status()
    data = r.json()
    assert isinstance(data, dict)
    assert "models" in data
    assert isinstance(data["models"], list)


@pytest.mark.ollama_live
@pytest.mark.integration
def test_live_http_graph_rag_health_shows_ollama_green() -> None:
    """Full ASGI stack: ``GET /graph-rag/health`` must report Ollama reachable with model present."""
    _require_live_ollama()
    reset_graph_rag_repo()
    with TestClient(app) as client:
        r = client.get("/graph-rag/health")
    assert r.status_code == 200
    o = (r.json() or {}).get("ollama") or {}
    assert o.get("configured") is True
    assert o.get("reachable") is True, o.get("detail")
    assert o.get("model_available") is True, o.get("detail")


@pytest.mark.ollama_live
@pytest.mark.integration
def test_live_ollama_health_bundle_reports_green() -> None:
    """``build_graph_rag_health`` must see Ollama up and the configured model in ``/api/tags``."""
    _require_live_ollama()
    settings = Settings()
    repo = MemoryGraphRagRepository()
    bundle = _await(build_graph_rag_health(repo, settings))

    assert bundle.ollama.configured is True
    assert bundle.ollama.reachable is True, bundle.ollama.detail
    assert bundle.ollama.model_available is True, (
        f"Pull the model in Ollama or set OLLAMA_MODEL to one that exists: {bundle.ollama.detail!r}"
    )
    assert (bundle.ollama.base_url or "").startswith("http")


@pytest.mark.ollama_live
@pytest.mark.integration
def test_live_ollama_chat_completion_smoke() -> None:
    """``POST /api/chat`` must return non-empty content (same endpoint as ``include_llm_answer``)."""
    _require_live_ollama()
    settings = Settings()
    base = (settings.ollama_base_url or "").strip().rstrip("/")
    model = (settings.ollama_model or "").strip() or "tinyllama"
    ctx = min(int(settings.ollama_chat_num_ctx), 4096)

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with exactly the single word: OK"}],
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": 32, "num_ctx": ctx},
    }

    with httpx.Client(timeout=120.0) as client:
        r = client.post(f"{base}/api/chat", json=payload)
    r.raise_for_status()
    data = r.json()
    msg = data.get("message") if isinstance(data, dict) else None
    content = msg.get("content") if isinstance(msg, dict) else None
    assert isinstance(content, str) and content.strip(), data
