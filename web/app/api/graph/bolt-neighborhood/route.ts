import { NextResponse } from "next/server";
import { createBoltDriver } from "@/lib/bolt-driver";
import { boltConnectPreflightResponse, resolveBoltEnv } from "@/lib/bolt-env";
import { boltUpstreamErrorResponse } from "@/lib/bolt-neo4j-errors";
import { buildSubgraphFromBolt, propsFromNeoNode } from "@/lib/bolt-subgraph";
import {
  chunkIdFromBoltNeighborhoodBody,
  closeNeo4jDriverSafely,
  datasetFromBoltNeighborhoodBody,
  isBoltNeighborhoodJsonObject,
} from "@/lib/bolt-route-helpers";

export const runtime = "nodejs";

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
  if (!isBoltNeighborhoodJsonObject(body)) {
    return NextResponse.json({ error: "Expected a JSON object body" }, { status: 400 });
  }
  const chunkId = chunkIdFromBoltNeighborhoodBody(body);
  if (chunkId.length < 8) {
    return NextResponse.json({ error: "chunkId is required (min 8 chars)" }, { status: 400 });
  }
  const dataset = datasetFromBoltNeighborhoodBody(body);

  const driver = createBoltDriver(uri, user, password, process.env);
  try {
    const session = driver.session({ database });
    try {
      const main = await session.run(
        `
        MATCH (c:TranscriptChunk)
        WHERE c.chunk_id = $chunkId AND c.dataset = $dataset
        OPTIONAL MATCH (v:Video)
        WHERE v.video_id = c.video_id AND v.dataset = $dataset
        RETURN c AS chunk, v AS video
        LIMIT 1
        `,
        { chunkId, dataset },
      );

      const row = main.records[0];
      if (!row) {
        return NextResponse.json({ error: "No chunk found for chunk_id" }, { status: 404 });
      }

      const chunkProps = propsFromNeoNode(row.get("chunk"));
      if (!chunkProps) {
        return NextResponse.json({ error: "Unexpected chunk record shape" }, { status: 500 });
      }

      const videoProps = propsFromNeoNode(row.get("video"));

      const midsRaw = chunkProps.mention_entities;
      const mids: string[] = Array.isArray(midsRaw)
        ? midsRaw.map((x) => String(x)).filter(Boolean)
        : [];

      let entityPropsList: Record<string, unknown>[] = [];
      if (mids.length > 0) {
        const ent = await session.run(
          `
          MATCH (e:Entity)
          WHERE e.entity_id IN $mids
          RETURN e AS entity
          `,
          { mids },
        );
        entityPropsList = ent.records
          .map((r) => propsFromNeoNode(r.get("entity")))
          .filter((p): p is Record<string, unknown> => p !== null);
      }

      const subgraph = buildSubgraphFromBolt(chunkProps, videoProps, entityPropsList);
      return NextResponse.json({ subgraph, source: "neo4j-bolt" });
    } finally {
      await session.close();
    }
  } catch (e) {
    return boltUpstreamErrorResponse(e, process.env);
  } finally {
    await closeNeo4jDriverSafely(driver);
  }
}
