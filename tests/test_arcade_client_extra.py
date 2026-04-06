"""ArcadeDbHttpClient extra methods (mocked)."""

from __future__ import annotations

import httpx
import pytest
import respx

from mkgrag_rag.arcade_client import ArcadeDbHttpClient


@pytest.mark.unit
@respx.mock
def test_arcade_cypher_and_server_info() -> None:
    respx.post("http://adb:2480/api/v1/command/db1").mock(
        return_value=httpx.Response(200, json={"result": []}),
    )
    respx.get("http://adb:2480/api/v1/server").mock(return_value=httpx.Response(200, json={"ok": True}))
    c = ArcadeDbHttpClient("http://adb:2480", "db1", "root", "pw")
    try:
        assert c.cypher("MATCH (n) RETURN n LIMIT 1") == {"result": []}
        assert c.server_info() == {"ok": True}
    finally:
        c.close()
