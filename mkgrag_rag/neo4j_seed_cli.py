"""CLI: seed or append synthetic YouTube-shaped videos to Neo4j."""

from __future__ import annotations

import argparse
import os
import random
import sys
from contextlib import suppress
from typing import TYPE_CHECKING, cast

from mkgrag_api.settings import Settings, reset_settings_cache
from mkgrag_rag.models import DatasetName
from mkgrag_rag.neo4j_repository import Neo4jGraphRagRepository, apply_neo4j_schema_constraints
from mkgrag_rag.synthetic_youtube_bulk import (
    SYNTHETIC_YT_VIDEO_PREFIX,
    build_synthetic_youtube_memory,
    delete_synthetic_youtube_neo4j,
)

if TYPE_CHECKING:
    from neo4j import Driver


def _dataset(raw: str) -> DatasetName:
    s = raw.strip().lower()
    if s in ("small", "medium", "large", "catalog"):
        return cast(DatasetName, s)
    print(f"Invalid dataset {raw!r}; use small|medium|large|catalog", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    from neo4j import GraphDatabase

    parser = argparse.ArgumentParser(description="Seed Neo4j with synthetic YouTube-shaped videos.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_seed = sub.add_parser("seed", help="Delete existing synthetic:yt:* rows, then insert N videos.")
    p_seed.add_argument("--count", type=int, default=100, help="Number of videos (default 100).")
    p_seed.add_argument(
        "--dataset",
        default=os.environ.get("MKGRAG_SEED_DATASET", "catalog"),
        help="Dataset tag on vertices (default catalog).",
    )
    p_seed.add_argument("--embedding-dim", type=int, default=int(os.environ.get("EMBEDDING_DIM", "384")))
    p_seed.add_argument("--rng-seed", type=int, default=None, help="Optional RNG seed for reproducible titles.")

    p_add = sub.add_parser("add", help="Append N new videos without deleting existing rows.")
    p_add.add_argument("--count", type=int, default=100)
    p_add.add_argument(
        "--dataset",
        default=os.environ.get("MKGRAG_SEED_DATASET", "catalog"),
    )
    p_add.add_argument("--embedding-dim", type=int, default=int(os.environ.get("EMBEDDING_DIM", "384")))
    p_add.add_argument("--rng-seed", type=int, default=None)

    for p in (p_seed, p_add):
        p.add_argument(
            "--uri",
            default=os.environ.get("NEO4J_URI", "").strip(),
            help="Bolt URI (or NEO4J_URI), e.g. bolt://127.0.0.1:17687 (compose default published port).",
        )
        p.add_argument("--user", default=os.environ.get("NEO4J_USER", "neo4j"))
        p.add_argument("--password", default=os.environ.get("NEO4J_PASSWORD", ""))
        p.add_argument("--database", default=os.environ.get("NEO4J_DATABASE", "neo4j"))

    args = parser.parse_args()
    if args.count < 1:
        print("--count must be >= 1", file=sys.stderr)
        sys.exit(2)
    if not args.uri:
        print("Neo4j URI required: pass --uri or set NEO4J_URI", file=sys.stderr)
        sys.exit(2)

    dataset = _dataset(args.dataset)
    rng = random.Random(args.rng_seed)

    reset_settings_cache()
    st = Settings()
    if st.neo4j_bolt_auth_disabled:
        driver: Driver = GraphDatabase.driver(args.uri)
    else:
        driver = GraphDatabase.driver(args.uri, auth=(args.user, args.password))
    repo: Neo4jGraphRagRepository | None = None
    try:
        with suppress(Exception):
            apply_neo4j_schema_constraints(driver, database=args.database)
        if args.cmd == "seed":
            delete_synthetic_youtube_neo4j(driver, database=args.database, dataset=dataset)
            mem = build_synthetic_youtube_memory(
                args.count,
                rng=rng,
                dataset=dataset,
                embedding_dim=args.embedding_dim,
                sequential_ids=True,
                id_offset=0,
            )
        else:
            mem = build_synthetic_youtube_memory(
                args.count,
                rng=rng,
                dataset=dataset,
                embedding_dim=args.embedding_dim,
                sequential_ids=False,
            )

        repo = Neo4jGraphRagRepository(driver, database=args.database, auto_seed_if_empty=False)
        repo.replace_state(mem.state)
        repo.write_memory_to_neo4j(dataset)
        n_vid = sum(1 for v in mem.state.videos.values() if str(v.video_id).startswith(SYNTHETIC_YT_VIDEO_PREFIX))
        n_chunks = len(mem.state.chunks)
        print(f"OK: wrote {n_vid} videos, {n_chunks} chunks (dataset={dataset}, prefix={SYNTHETIC_YT_VIDEO_PREFIX!r}).")
    finally:
        if repo is not None:
            repo.close()
        else:
            driver.close()


if __name__ == "__main__":
    main()
