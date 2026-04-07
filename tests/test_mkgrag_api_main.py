"""mkgrag_api.main entrypoint."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from mkgrag_api.main import app, run


@pytest.mark.unit
def test_root_health() -> None:
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok", "service": "mkgrag-api"}


@pytest.mark.unit
def test_run_delegates_to_uvicorn() -> None:
    with patch("uvicorn.run") as m_run:
        run()
    m_run.assert_called_once()
    _args, kwargs = m_run.call_args
    assert kwargs.get("host") == "0.0.0.0"
    assert kwargs.get("port") == 8088
    pos = m_run.call_args[0]
    assert pos[0] == "mkgrag_api.main:app"
