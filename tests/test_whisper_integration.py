"""Live Whisper HTTP health integration — same probe as :func:`mkgrag_api.graph_rag_health._probe_whisper`.

Skipped by default (not in CI). Run after ``make dev-setup`` or ``make docker-whisper`` so port 9000 answers
``GET /health``::

    export MKGRAG_LIVE_WHISPER=1
    # WHISPER_BASE_URL / WHISPER_HEALTH_PATH from .env or env
    uv run pytest tests/test_whisper_integration.py -v -m whisper_live
"""

from __future__ import annotations

import asyncio
import os

import httpx
import pytest
from fastapi.testclient import TestClient

from mkgrag_api.graph_rag_health import _probe_whisper, build_graph_rag_health
from mkgrag_api.main import app
from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_rag.memory_repository import MemoryGraphRagRepository


def _live_whisper_enabled() -> bool:
    v = (os.environ.get("MKGRAG_LIVE_WHISPER") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _require_live_whisper() -> None:
    if not _live_whisper_enabled():
        pytest.skip("Set MKGRAG_LIVE_WHISPER=1 to run live Whisper integration tests")
    reset_settings_cache()
    base = (Settings().whisper_base_url or "").strip()
    if not base:
        pytest.skip(
            "WHISPER_BASE_URL must be set (environment or .env in repo root) for live Whisper tests",
        )


def _await(coro):  # noqa: ANN001
    return asyncio.run(coro)


@pytest.mark.whisper_live
@pytest.mark.integration
def test_live_whisper_http_health_get() -> None:
    """``GET {WHISPER_BASE_URL}{WHISPER_HEALTH_PATH}`` must return 2xx (nginx stub returns 200)."""
    _require_live_whisper()
    settings = Settings()
    base = (settings.whisper_base_url or "").strip().rstrip("/")
    path = (settings.whisper_health_path or "/health").strip() or "/health"
    if not path.startswith("/"):
        path = "/" + path
    assert base, "WHISPER_BASE_URL resolved empty after Settings()"

    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{base}{path}")
    assert 200 <= r.status_code < 300, (r.status_code, r.text[:200])


@pytest.mark.whisper_live
@pytest.mark.integration
def test_live_http_graph_rag_health_shows_whisper_green() -> None:
    """``GET /graph-rag/health`` must report Whisper configured and reachable."""
    _require_live_whisper()
    with TestClient(app) as client:
        r = client.get("/graph-rag/health")
    assert r.status_code == 200
    w = (r.json() or {}).get("whisper") or {}
    assert w.get("configured") is True
    assert w.get("reachable") is True, w.get("detail")
    assert w.get("http_status") == 200


@pytest.mark.whisper_live
@pytest.mark.integration
def test_live_whisper_probe_bundle_reports_green() -> None:
    """``_probe_whisper`` / ``build_graph_rag_health`` must see the health endpoint as OK."""
    _require_live_whisper()
    settings = Settings()
    out = _await(_probe_whisper(settings))
    assert out["configured"] is True
    assert out["reachable"] is True, out.get("detail")
    assert out.get("http_status") == 200

    repo = MemoryGraphRagRepository()
    bundle = _await(build_graph_rag_health(repo, settings))
    assert bundle.whisper.configured is True
    assert bundle.whisper.reachable is True, bundle.whisper.detail
    assert (bundle.whisper.base_url or "").startswith("http")
