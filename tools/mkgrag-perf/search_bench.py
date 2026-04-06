#!/usr/bin/env python3
"""Manual Graph RAG search latency harness (not used in CI).

Examples:
  MAM_API_BASE_URL=http://127.0.0.1:8000 uv run python tools/mkgrag-perf/search_bench.py --queries 20 --concurrency 4
"""

from __future__ import annotations

import argparse
import asyncio
import os
import statistics
import time
from typing import Any

import httpx


async def _one(client: httpx.AsyncClient, base: str, body: dict[str, Any]) -> float:
    t0 = time.perf_counter()
    r = await client.post(f"{base}/graph-rag/search", json=body, timeout=120.0)
    r.raise_for_status()
    return time.perf_counter() - t0


async def main_async() -> None:
    p = argparse.ArgumentParser(description="MKGRAG /graph-rag/search bench")
    p.add_argument("--base-url", default=os.environ.get("MAM_API_BASE_URL", "http://127.0.0.1:8000"))
    p.add_argument("--queries", type=int, default=10, help="Total requests")
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--query-text", default="metal suit flying hero")
    args = p.parse_args()
    base = args.base_url.rstrip("/")
    body = {
        "query": args.query_text,
        "top_k": 8,
        "dataset": "small",
        "include_subgraph": False,
        "include_llm_answer": False,
    }
    sem = asyncio.Semaphore(args.concurrency)

    async def bounded(client: httpx.AsyncClient) -> float:
        async with sem:
            return await _one(client, base, body)

    async with httpx.AsyncClient() as client:
        latencies = await asyncio.gather(*[bounded(client) for _ in range(args.queries)])
    latencies = sorted(latencies)
    print(f"base={base} n={len(latencies)} concurrency={args.concurrency}")
    print(f"p50_ms={1000 * statistics.median(latencies):.1f}")
    print(f"p95_ms={1000 * latencies[int(0.95 * (len(latencies) - 1))]:.1f}")
    print(f"max_ms={1000 * latencies[-1]:.1f}")


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
