"""Unit tests for :mod:`mkgrag_api.graph_rag_health` (Ollama / Whisper probes)."""

from __future__ import annotations

import asyncio

import httpx
import pytest
import respx

from mkgrag_api.graph_rag_health import (
    _ollama_target_in_tags,
    _probe_ollama,
    _probe_whisper,
    build_graph_rag_health,
)
from mkgrag_api.settings import Settings
from mkgrag_rag.memory_repository import MemoryGraphRagRepository
from mkgrag_rag.seed import load_superhero_synthetic_corpus, stable_fake_embedding


def _await(coro):  # noqa: ANN001
    return asyncio.run(coro)


@pytest.mark.unit
def test_ollama_target_in_tags_matches() -> None:
    assert _ollama_target_in_tags(["tinyllama:latest"], "tinyllama") is True
    assert _ollama_target_in_tags(["TinyLlama:latest"], "tinyllama") is True
    assert _ollama_target_in_tags(["mistral:7b"], "mistral") is True
    assert _ollama_target_in_tags(["x"], "mistral") is False
    assert _ollama_target_in_tags([""], "tinyllama") is False


@pytest.mark.unit
def test_ollama_target_in_tags_empty_model_name() -> None:
    assert _ollama_target_in_tags(["a"], "") is False


@pytest.mark.unit
def test_ollama_target_in_tags_empty_base_when_model_is_colon_only() -> None:
    """``want.split(':')[0]`` can be empty when configured model is only a colon prefix."""
    assert _ollama_target_in_tags(["tinyllama:latest"], ":") is False


@pytest.mark.unit
def test_probe_ollama_not_configured() -> None:
    s = Settings(ollama_base_url="  ")
    out = _await(_probe_ollama(s))
    assert out["configured"] is False
    assert "OLLAMA_BASE_URL" in (out["detail"] or "")


@pytest.mark.unit
def test_probe_ollama_success_model_found(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://ollama-x.test/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "mistral:latest"}]}),
    )
    s = Settings(ollama_base_url="http://ollama-x.test", ollama_model="mistral")
    out = _await(_probe_ollama(s))
    assert out["reachable"] is True
    assert out["model_available"] is True
    assert out["detail"] is None


@pytest.mark.unit
def test_probe_ollama_success_model_missing(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://ollama-y.test/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "other:latest"}]}),
    )
    s = Settings(ollama_base_url="http://ollama-y.test", ollama_model="missing-model")
    out = _await(_probe_ollama(s))
    assert out["reachable"] is True
    assert out["model_available"] is False
    assert out["detail"] and "not found" in out["detail"]


@pytest.mark.unit
def test_probe_ollama_http_error(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://ollama-z.test/api/tags").mock(return_value=httpx.Response(503, text="no"))
    s = Settings(ollama_base_url="http://ollama-z.test")
    out = _await(_probe_ollama(s))
    assert out["reachable"] is False
    assert out["detail"]


@pytest.mark.unit
def test_probe_ollama_non_dict_and_malformed_models(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://ollama-a.test/api/tags").mock(return_value=httpx.Response(200, json=[]))
    s = Settings(ollama_base_url="http://ollama-a.test", ollama_model="tinyllama")
    out = _await(_probe_ollama(s))
    assert out["model_available"] is False

    respx_mock.get("http://ollama-b.test/api/tags").mock(
        return_value=httpx.Response(
            200,
            json={"models": [{"nope": 1}, {"name": "tinyllama:latest"}, "bad", {"name": None}]},
        ),
    )
    s2 = Settings(ollama_base_url="http://ollama-b.test", ollama_model="tinyllama")
    out2 = _await(_probe_ollama(s2))
    assert out2["model_available"] is True


@pytest.mark.unit
def test_probe_whisper_not_configured() -> None:
    s = Settings(whisper_base_url="", whisper_health_path="")
    out = _await(_probe_whisper(s))
    assert out["configured"] is False
    assert out["health_path"] == "/health"


@pytest.mark.unit
def test_probe_whisper_path_prepends_slash(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://whisper.test/ready").mock(return_value=httpx.Response(200, json={}))
    s = Settings(whisper_base_url="http://whisper.test", whisper_health_path="ready")
    out = _await(_probe_whisper(s))
    assert out["reachable"] is True
    assert out["health_path"] == "/ready"


@pytest.mark.unit
def test_probe_whisper_http_non_2xx(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://whisper.test/health").mock(return_value=httpx.Response(500, text="err"))
    s = Settings(whisper_base_url="http://whisper.test", whisper_health_path="/health")
    out = _await(_probe_whisper(s))
    assert out["reachable"] is False
    assert out["http_status"] == 500
    assert out["detail"] and "500" in out["detail"]


@pytest.mark.unit
def test_probe_whisper_connection_error(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("http://whisper-miss.test/health").mock(side_effect=httpx.ConnectError("nope", request=None))
    s = Settings(whisper_base_url="http://whisper-miss.test")
    out = _await(_probe_whisper(s))
    assert out["reachable"] is False
    assert out["http_status"] is None
    assert "nope" in (out["detail"] or "")


@pytest.mark.unit
def test_build_graph_rag_health_with_repo_state() -> None:
    repo = MemoryGraphRagRepository()
    load_superhero_synthetic_corpus(
        repo,
        dataset="small",
        embedding_dim=8,
        embed=lambda t: stable_fake_embedding(t, 8),
    )
    s = Settings(mkgrag_backend="memory", mkgrag_default_dataset="small")
    bundle = _await(build_graph_rag_health(repo, s))
    assert bundle.chunk_count > 0
    assert bundle.backend == "memory"


@pytest.mark.unit
def test_build_graph_rag_health_repo_without_state() -> None:
    class NoState:
        pass

    s = Settings()
    bundle = _await(build_graph_rag_health(NoState(), s))  # type: ignore[arg-type]
    assert bundle.chunk_count == -1
