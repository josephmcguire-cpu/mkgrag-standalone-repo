"""Contract tests: Docker + examples default to Neo4j without native auth + client ``NEO4J_BOLT_AUTH_DISABLED``.

These guard the documented local-dev stack (compose ``NEO4J_AUTH`` default ``none``, empty Bolt password, flag ``1``).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_sync_module():
    path = REPO_ROOT / "scripts" / "sync_neo4j_env_web.py"
    spec = importlib.util.spec_from_file_location("_sync_neo4j_env_web", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_env_file(text: str) -> dict[str, str]:
    mod = _load_sync_module()
    return mod._parse_env(text)  # type: ignore[attr-defined]


@pytest.mark.unit
def test_docker_compose_neo4j_auth_defaults_to_none() -> None:
    yml = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "NEO4J_AUTH: ${NEO4J_AUTH:-none}" in yml


@pytest.mark.unit
def test_env_example_neo4j_no_auth_client_defaults() -> None:
    blob = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    vals = _parse_env_file(blob)
    assert vals.get("NEO4J_BOLT_AUTH_DISABLED") == "1"
    assert vals.get("NEO4J_PASSWORD") == ""
    assert "bolt://" in (vals.get("NEO4J_URI") or "")


@pytest.mark.unit
def test_web_env_example_neo4j_no_auth_client_defaults() -> None:
    blob = (REPO_ROOT / "web" / ".env.example").read_text(encoding="utf-8")
    vals = _parse_env_file(blob)
    assert vals.get("NEO4J_BOLT_AUTH_DISABLED") == "1"
    assert vals.get("NEO4J_PASSWORD") == ""


@pytest.mark.unit
def test_sync_neo4j_env_web_upserts_web_env_local(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load_sync_module()
    (tmp_path / "web").mkdir()
    (tmp_path / ".env").write_text(
        "FOO=bar\n"
        "NEO4J_URI=bolt://example:17687\n"
        "NEO4J_USER=neo4j\n"
        "NEO4J_PASSWORD=\n"
        "NEO4J_DATABASE=neo4j\n"
        "NEO4J_BOLT_AUTH_DISABLED=1\n",
        encoding="utf-8",
    )
    (tmp_path / "web" / ".env.local").write_text(
        "NEXT_PUBLIC_MKGRAG_API_URL=http://127.0.0.1:8088\n"
        "NEO4J_URI=bolt://old:1\n"
        "NEO4J_PASSWORD=secret\n",
        encoding="utf-8",
    )
    assert mod.run_sync(tmp_path) == 0
    out = (tmp_path / "web" / ".env.local").read_text(encoding="utf-8")
    assert "bolt://example:17687" in out
    assert any(line.strip() == "NEO4J_PASSWORD=" for line in out.splitlines())
    assert "NEO4J_BOLT_AUTH_DISABLED=1" in out
    assert "secret" not in out
    err = capsys.readouterr().err
    assert "updated" in err


@pytest.mark.unit
def test_sync_neo4j_env_web_no_op_when_already_matches(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load_sync_module()
    (tmp_path / "web").mkdir()
    content = (
        "NEO4J_URI=bolt://x\n"
        "NEO4J_USER=neo4j\n"
        "NEO4J_PASSWORD=\n"
        "NEO4J_DATABASE=neo4j\n"
        "NEO4J_BOLT_AUTH_DISABLED=1\n"
    )
    (tmp_path / ".env").write_text(content, encoding="utf-8")
    (tmp_path / "web" / ".env.local").write_text(content, encoding="utf-8")
    assert mod.run_sync(tmp_path) == 0
    err = capsys.readouterr().err
    assert "no changes" in err
