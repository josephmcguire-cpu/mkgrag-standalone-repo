import neo4j from "neo4j-driver";
import { NextResponse } from "next/server";
import { createBoltDriver } from "@/lib/bolt-driver";
import { boltConnectPreflightResponse, resolveBoltEnv } from "@/lib/bolt-env";
import { boltUpstreamErrorResponse } from "@/lib/bolt-neo4j-errors";
import { buildFullKnowledgeGraph } from "@/lib/build-full-graph";
import { propsFromNeoNode } from "@/lib/bolt-subgraph";
import {
  closeNeo4jDriverSafely,
  fullGraphCapsFromBody,
  isBoltFullGraphJsonObject,
} from "@/lib/bolt-route-helpers";
import { parseDatasetName } from "@/lib/mkgrag-types";

export const runtime = "nodejs";

const ENTITY_BATCH = 400;

function propsRows(records: neo4j.Record[], key: string): Record<string, unknown>[] {
  const out: Record<string, unknown>[] = [];
  for (const rec of records) {
    const p = propsFromNeoNode(rec.get(key));
    if (p) {
      out.push(p);
    }
  }
  return out;
}

async function loadEntitiesByIds(
  session: neo4j.Session,
  ids: string[],
): Promise<Record<string, unknown>[]> {
  if (ids.length === 0) {
    return [];
  }
  const all: Record<string, unknown>[] = [];
  for (let i = 0; i < ids.length; i += ENTITY_BATCH) {
    const batch = ids.slice(i, i + ENTITY_BATCH);
    const r = await session.run(
      `
      MATCH (e:Entity)
      WHERE e.entity_id IN $ids
      RETURN e AS entity
      `,
      { ids: batch },
    );
    all.push(...propsRows(r.records, "entity"));
  }
  return all;
}

export async function POST(req: Request) {
  const boltEnv = resolveBoltEnv();
  const preflight = boltConnectPreflightResponse(boltEnv);
  if (preflight) {
    return preflight;
  }
  const { uri, user, password, database } = boltEnv;

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON" }, { status: 400 });
  }
  if (!isBoltFullGraphJsonObject(body)) {
    return NextResponse.json({ error: "Expected a JSON object body" }, { status: 400 });
  }

  const dataset = parseDatasetName(body.dataset);
  const cap = fullGraphCapsFromBody(body);
  const capLim = neo4j.int(cap);

  const driver = createBoltDriver(uri, user, password, process.env);
  try {
    const session = driver.session({ database });
    try {
      const vRes = await session.run(
        `
        MATCH (v:Video)
        WHERE v.dataset = $dataset
        RETURN properties(v) AS props
        LIMIT $cap
        `,
        { dataset, cap: capLim },
      );
      const videos = vRes.records.map((rec) => rec.get("props") as Record<string, unknown>);

      const cRes = await session.run(
        `
        MATCH (c:TranscriptChunk)
        WHERE c.dataset = $dataset
        RETURN properties(c) AS props
        LIMIT $cap
        `,
        { dataset, cap: capLim },
      );
      const chunks = cRes.records.map((rec) => rec.get("props") as Record<string, unknown>);

      const mentionIds = new Set<string>();
      for (const ch of chunks) {
        const raw = ch.mention_entities;
        if (Array.isArray(raw)) {
          for (const m of raw) {
            const s = String(m).trim();
            if (s) {
              mentionIds.add(s);
            }
          }
        }
      }

      const channelIds = new Set<string>();
      for (const v of videos) {
        const ch = String(v.channel_id ?? "").trim();
        if (ch) {
          channelIds.add(ch);
        }
      }

      const entities = await loadEntitiesByIds(session, [...mentionIds]);

      let channels: Record<string, unknown>[] = [];
      const cids = [...channelIds];
      if (cids.length > 0) {
        const chRes = await session.run(
          `
          MATCH (ch:Channel)
          WHERE ch.channel_id IN $cids
          RETURN properties(ch) AS props
          LIMIT $cap
          `,
          { cids, cap: capLim },
        );
        channels = chRes.records.map((rec) => rec.get("props") as Record<string, unknown>);
      }

      const truncated =
        videos.length >= cap ||
        chunks.length >= cap ||
        entities.length < mentionIds.size ||
        channels.length < channelIds.size;

      const subgraph = buildFullKnowledgeGraph(videos, chunks, entities, channels);

      return NextResponse.json({
        subgraph,
        source: "neo4j-bolt",
        dataset,
        limitPerLabel: cap,
        truncated,
        stats: {
          videos: videos.length,
          chunks: chunks.length,
          entities: entities.length,
          channels: channels.length,
          nodes: subgraph.nodes.length,
          edges: subgraph.edges.length,
        },
      });
    } finally {
      await session.close();
    }
  } catch (e) {
    return boltUpstreamErrorResponse(e, process.env);
  } finally {
    await closeNeo4jDriverSafely(driver);
  }
}
