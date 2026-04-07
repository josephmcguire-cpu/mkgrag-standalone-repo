#!/usr/bin/env python3
"""Copy Neo4j-related keys from repo root .env into web/.env.local (upsert).

Next.js only auto-loads env files under web/; the API loads root .env via Pydantic.
Running this from `make dev-setup` keeps Bolt credentials aligned for `make dev`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_ENV = ROOT / "web" / ".env.local"
ROOT_ENV = ROOT / ".env"

KEYS = (
    "NEO4J_URI",
    "NEO4J_USER",
    "NEO4J_PASSWORD",
    "NEO4J_DATABASE",
    "NEO4J_BOLT_AUTH_DISABLED",
)


def _parse_env(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip() or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[k] = v
    return out


def _line_key(line: str) -> str | None:
    head = line.split("#", 1)[0].strip()
    if not head or "=" not in head:
        return None
    return head.partition("=")[0].strip()


def _upsert(lines: list[str], updates: dict[str, str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        lk = _line_key(line)
        if lk is not None and lk in updates:
            out.append(f"{lk}={updates[lk]}")
            seen.add(lk)
        else:
            out.append(line)
    for k in KEYS:
        if k in updates and k not in seen:
            out.append(f"{k}={updates[k]}")
    return out


def run_sync(base: Path | None = None) -> int:
    """Copy NEO4J_* from ``base/.env`` into ``base/web/.env.local``. ``base`` defaults to repo root."""
    root = base or ROOT
    root_env = root / ".env"
    web_env = root / "web" / ".env.local"
    if not root_env.is_file():
        return 0
    blob = root_env.read_text(encoding="utf-8")
    root_vals = {k: v for k, v in _parse_env(blob).items() if k in KEYS}
    if not root_vals:
        print("sync-neo4j-env-web: skipped (no NEO4J_* keys in .env)", file=sys.stderr)
        return 0
    prior = web_env.read_text(encoding="utf-8") if web_env.is_file() else ""
    new_body = "\n".join(_upsert(prior.splitlines(), root_vals)) + "\n"
    if new_body != prior:
        web_env.parent.mkdir(parents=True, exist_ok=True)
        web_env.write_text(new_body, encoding="utf-8")
        print("sync-neo4j-env-web: updated web/.env.local from repo .env (NEO4J_*)", file=sys.stderr)
    else:
        print(
            "sync-neo4j-env-web: web/.env.local already matches .env for NEO4J_* (no changes)",
            file=sys.stderr,
        )
    return 0


def main() -> int:
    return run_sync()


if __name__ == "__main__":
    raise SystemExit(main())
