"""ArcadeDB HTTP client with mocked transport."""

from __future__ import annotations

import httpx
import pytest
import respx

from mkgrag_rag.arcade_client import ArcadeDbHttpClient


@pytest.mark.unit
@respx.mock
def test_arcade_sql_posts_json() -> None:
    respx.post("http://adb:2480/api/v1/command/db1").mock(
        return_value=httpx.Response(200, json={"result": [{"a": 1}]}),
    )

    c = ArcadeDbHttpClient("http://adb:2480", "db1", "root", "pw")
    try:
        out = c.sql("SELECT FROM X")
        assert out["result"][0]["a"] == 1
    finally:
        c.close()


@pytest.mark.unit
@respx.mock
def test_arcade_server_command() -> None:
    respx.post("http://adb:2480/api/v1/server").mock(return_value=httpx.Response(200, json={"ok": True}))
    c = ArcadeDbHttpClient("http://adb:2480", "db1", "root", "pw")
    try:
        assert c.server_command("create database db1") == {"ok": True}
    finally:
        c.close()
