"""End-to-end check: Ollama and Whisper both green in a single ``GET /graph-rag/health`` response.

Opt-in only::

    make test-integration
    # or:
    export MKGRAG_LIVE_SERVICES=1
    # OLLAMA_BASE_URL, WHISPER_BASE_URL, WHISPER_HEALTH_PATH (e.g. from .env)
    uv run pytest tests/test_services_live_integration.py -v -m services_live

Requires Ollama listening (``ollama serve``) and the Whisper stub (``make docker-whisper``) or equivalent.
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from mkgrag_api.main import app
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_api.state import reset_graph_rag_repo


def _services_live_enabled() -> bool:
    v = (os.environ.get("MKGRAG_LIVE_SERVICES") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _require_services_live() -> None:
    if not _services_live_enabled():
        pytest.skip("Set MKGRAG_LIVE_SERVICES=1 for combined Ollama + Whisper live health test")
    reset_settings_cache()
    s = Settings()
    if not (s.ollama_base_url or "").strip():
        pytest.skip("OLLAMA_BASE_URL must be set (environment or .env in repo root)")
    if not (s.whisper_base_url or "").strip():
        pytest.skip("WHISPER_BASE_URL must be set (environment or .env in repo root)")


@pytest.mark.services_live
@pytest.mark.integration
def test_live_graph_rag_health_ollama_and_whisper_green() -> None:
    """Full stack: both satellite services reachable with models/health OK."""
    _require_services_live()
    reset_graph_rag_repo()
    with TestClient(app) as client:
        r = client.get("/graph-rag/health")
    assert r.status_code == 200
    body = r.json() or {}
    o = body.get("ollama") or {}
    w = body.get("whisper") or {}

    assert o.get("configured") is True
    assert o.get("reachable") is True, o.get("detail")
    assert o.get("model_available") is True, o.get("detail")

    assert w.get("configured") is True
    assert w.get("reachable") is True, w.get("detail")
    assert w.get("http_status") == 200
