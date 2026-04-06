"""Minimal ArcadeDB HTTP/JSON client (no JVM driver required)."""

from __future__ import annotations

from typing import Any

import httpx


class ArcadeDbHttpClient:
    """POST ``/api/v1/command/{database}`` and ``/api/v1/server`` helpers."""

    def __init__(
        self,
        base_url: str,
        database: str,
        user: str,
        password: str,
        *,
        timeout_sec: float = 60.0,
    ) -> None:
        root = base_url.rstrip("/")
        self._root = root
        self._database = database
        self._auth = (user, password)
        self._timeout = timeout_sec
        self._client = httpx.Client(base_url=root, auth=self._auth, timeout=timeout_sec)

    @property
    def database(self) -> str:
        return self._database

    def close(self) -> None:
        self._client.close()

    def server_command(self, command: str) -> Any:
        """Run a server-level command (e.g. ``create database mkgrag``)."""
        r = self._client.post(
            "/api/v1/server",
            json={"command": command},
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return r.json()

    def sql(self, command: str, params: dict[str, Any] | None = None) -> Any:
        """Execute SQL against the configured database."""
        body: dict[str, Any] = {"language": "sql", "command": command}
        if params:
            body["params"] = params
        r = self._client.post(
            f"/api/v1/command/{self._database}",
            json=body,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return r.json()

    def cypher(self, command: str, params: dict[str, Any] | None = None) -> Any:
        """Execute Cypher against the configured database."""
        body: dict[str, Any] = {"language": "cypher", "command": command}
        if params:
            body["params"] = params
        r = self._client.post(
            f"/api/v1/command/{self._database}",
            json=body,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return r.json()

    def server_info(self) -> Any:
        r = self._client.get("/api/v1/server")
        r.raise_for_status()
        return r.json()
