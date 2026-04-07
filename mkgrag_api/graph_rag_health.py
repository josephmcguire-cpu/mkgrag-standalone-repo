"""Graph RAG `/graph-rag/health`: core repo stats plus optional Ollama and Whisper connectivity."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import BaseModel, Field

from mkgrag_api.settings import Settings
from mkgrag_rag.memory_repository import GraphRagRepository

log = logging.getLogger(__name__)


class OllamaServiceHealth(BaseModel):
    """LLM via Ollama (used when ``include_llm_answer`` is true on search)."""

    configured: bool = Field(description="False when ``OLLAMA_BASE_URL`` is unset (no probe).")
    base_url: str = Field(default="", description="Normalized base URL used for probes, or empty.")
    model: str = Field(default="", description="Model id from ``OLLAMA_MODEL`` (default tinyllama).")
    reachable: bool = Field(default=False, description="True when ``GET …/api/tags`` succeeded.")
    model_available: bool | None = Field(
        default=None,
        description="When reachable, whether that model appears in ``/api/tags`` (None if not probed).",
    )
    detail: str | None = Field(default=None, description="Error or hint when not OK.")


class WhisperServiceHealth(BaseModel):
    """ASR / Whisper HTTP service (ingest pipelines; optional in this PoC)."""

    configured: bool = Field(description="False when ``WHISPER_BASE_URL`` is unset (no probe).")
    base_url: str = Field(default="", description="Normalized base URL, or empty.")
    health_path: str = Field(default="/health", description="Path appended to base (``WHISPER_HEALTH_PATH``).")
    reachable: bool = Field(default=False, description="True when HTTP status is 2xx.")
    http_status: int | None = Field(default=None, description="Last HTTP status from the probe, if any.")
    detail: str | None = Field(default=None, description="Error message or short failure reason.")


class GraphRagHealthBundle(BaseModel):
    """Aggregate health for the graph RAG API and optional satellite services."""

    backend: str = Field(description="``MKGRAG_BACKEND`` value (e.g. memory, neo4j).")
    chunk_count: int = Field(
        description="In-memory chunk count when using ``MemoryGraphRagRepository``; -1 otherwise.",
    )
    dataset_default: str = Field(
        description="``MKGRAG_DEFAULT_DATASET`` (reporting; clients still send dataset on search).",
    )
    ollama: OllamaServiceHealth
    whisper: WhisperServiceHealth


def _ollama_target_in_tags(model_names: list[str], configured_model: str) -> bool:
    want = (configured_model or "tinyllama").strip().lower()
    base = want.split(":")[0].strip()
    if not base:
        return False
    for n in model_names:
        nl = (n or "").strip().lower()
        if not nl:
            continue
        head = nl.split(":")[0].strip()
        if nl == want or head == base or nl.startswith(base + ":"):
            return True
    return False


async def _probe_ollama(settings: Settings, timeout: float = 3.0) -> dict[str, Any]:
    base = (settings.ollama_base_url or "").strip().rstrip("/")
    model = (settings.ollama_model or "").strip() or "tinyllama"
    if not base:
        return {
            "configured": False,
            "base_url": "",
            "model": model,
            "reachable": False,
            "model_available": None,
            "detail": "OLLAMA_BASE_URL not set",
        }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.get(f"{base}/api/tags")
            r.raise_for_status()
            data = r.json()
            raw = data.get("models") if isinstance(data, dict) else None
            models = raw if isinstance(raw, list) else []
            names: list[str] = []
            for m in models:
                if isinstance(m, dict) and m.get("name") is not None:
                    names.append(str(m["name"]))
            available = _ollama_target_in_tags(names, model)
            return {
                "configured": True,
                "base_url": base,
                "model": model,
                "reachable": True,
                "model_available": available,
                "detail": None if available else f"Ollama is up but model {model!r} was not found in /api/tags",
            }
    except Exception as e:
        log.debug("mkgrag ollama health probe failed: %s", e)
        return {
            "configured": True,
            "base_url": base,
            "model": model,
            "reachable": False,
            "model_available": None,
            "detail": str(e),
        }


async def _probe_whisper(settings: Settings, timeout: float = 3.0) -> dict[str, Any]:
    base = (settings.whisper_base_url or "").strip().rstrip("/")
    path = (settings.whisper_health_path or "/health").strip() or "/health"
    if not path.startswith("/"):
        path = "/" + path
    if not base:
        return {
            "configured": False,
            "base_url": "",
            "health_path": path,
            "reachable": False,
            "http_status": None,
            "detail": "WHISPER_BASE_URL not set",
        }
    url = f"{base}{path}"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.get(url)
            ok = 200 <= r.status_code < 300
            return {
                "configured": True,
                "base_url": base,
                "health_path": path,
                "reachable": ok,
                "http_status": r.status_code,
                "detail": None if ok else f"HTTP {r.status_code}",
            }
    except Exception as e:
        log.debug("mkgrag whisper health probe failed: %s", e)
        return {
            "configured": True,
            "base_url": base,
            "health_path": path,
            "reachable": False,
            "http_status": None,
            "detail": str(e),
        }


async def build_graph_rag_health(repo: GraphRagRepository, settings: Settings) -> GraphRagHealthBundle:
    st = getattr(repo, "state", None)
    n = len(st.chunks) if st is not None else -1
    ollama, whisper = await _probe_ollama(settings), await _probe_whisper(settings)
    return GraphRagHealthBundle(
        backend=settings.mkgrag_backend,
        chunk_count=n,
        dataset_default=settings.mkgrag_default_dataset,
        ollama=OllamaServiceHealth(**ollama),
        whisper=WhisperServiceHealth(**whisper),
    )
