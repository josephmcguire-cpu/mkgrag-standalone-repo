import neo4j from "neo4j-driver";
import { NextResponse } from "next/server";
import { createBoltDriver } from "@/lib/bolt-driver";
import { boltConnectPreflightResponse, resolveBoltEnv } from "@/lib/bolt-env";
import { boltUpstreamErrorResponse } from "@/lib/bolt-neo4j-errors";
import {
  buildSubgraphFromBolt,
  mergeGraphSubgraphs,
  propsFromNeoNode,
} from "@/lib/bolt-subgraph";
import {
  closeNeo4jDriverSafely,
  datasetFromBoltNeighborhoodBody,
  isBoltSearchJsonObject,
  limitFromBoltSearchBody,
  textQueryFromBoltSearchBody,
} from "@/lib/bolt-route-helpers";

export const runtime = "nodejs";

const EXCERPT_LEN = 180;

/** Parameterized Cypher text search over TranscriptChunk (Neo4j Bolt). */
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
  if (!isBoltSearchJsonObject(body)) {
    return NextResponse.json({ error: "Expected a JSON object body" }, { status: 400 });
  }

  const needle = textQueryFromBoltSearchBody(body);
  if (needle.length < 2) {
    return NextResponse.json(
      { error: "textQuery (or q) must be at least 2 characters after trim" },
      { status: 400 },
    );
  }

  const dataset = datasetFromBoltNeighborhoodBody(body);
  const lim = limitFromBoltSearchBody(body);
  const limInt = neo4j.int(lim);

  const driver = createBoltDriver(uri, user, password, process.env);
  try {
    const session = driver.session({ database });
    try {
      const main = await session.run(
        `
        MATCH (c:TranscriptChunk)
        WHERE c.dataset = $dataset AND c.text CONTAINS $needle
        RETURN c
        LIMIT $lim
        `,
        { dataset, needle, lim: limInt },
      );

      const chunkRows: Record<string, unknown>[] = [];
      for (const rec of main.records) {
        const p = propsFromNeoNode(rec.get("c"));
        if (p) {
          chunkRows.push(p);
        }
      }

      if (chunkRows.length === 0) {
        return NextResponse.json({
          source: "neo4j-bolt",
          matchCount: 0,
          chunks: [],
          subgraph: { nodes: [], edges: [] },
        });
      }

      const videoIds = [
        ...new Set(
          chunkRows
            .map((p) => String(p.video_id ?? "").trim())
            .filter(Boolean),
        ),
      ];

      const allMids = new Set<string>();
      for (const p of chunkRows) {
        const raw = p.mention_entities;
        if (Array.isArray(raw)) {
          for (const x of raw) {
            const s = String(x).trim();
            if (s) {
              allMids.add(s);
            }
          }
        }
      }
      const mids = [...allMids];

      const videoMap = new Map<string, Record<string, unknown>>();
      if (videoIds.length > 0) {
        const vres = await session.run(
          `
          MATCH (v:Video)
          WHERE v.video_id IN $videoIds AND v.dataset = $dataset
          RETURN v
          `,
          { videoIds, dataset },
        );
        for (const rec of vres.records) {
          const vp = propsFromNeoNode(rec.get("v"));
          const vid = vp ? String(vp.video_id ?? "").trim() : "";
          if (vid) {
            videoMap.set(vid, vp!);
          }
        }
      }

      const entityMap = new Map<string, Record<string, unknown>>();
      if (mids.length > 0) {
        const eres = await session.run(
          `
          MATCH (e:Entity)
          WHERE e.entity_id IN $mids
          RETURN e
          `,
          { mids },
        );
        for (const rec of eres.records) {
          const ep = propsFromNeoNode(rec.get("e"));
          const eid = ep ? String(ep.entity_id ?? "").trim() : "";
          if (eid) {
            entityMap.set(eid, ep!);
          }
        }
      }

      const subs = chunkRows.map((chunkProps) => {
        const vid = String(chunkProps.video_id ?? "").trim();
        const vprops = vid ? videoMap.get(vid) ?? null : null;
        const rawM = chunkProps.mention_entities;
        const rowMids: string[] = Array.isArray(rawM)
          ? rawM.map((x) => String(x).trim()).filter(Boolean)
          : [];
        const entList = rowMids.map((id) => entityMap.get(id)).filter((x): x is Record<string, unknown> => !!x);
        return buildSubgraphFromBolt(chunkProps, vprops, entList);
      });

      const subgraph = mergeGraphSubgraphs(subs);

      const chunks = chunkRows.map((p) => {
        const cid = String(p.chunk_id ?? "");
        const text = String(p.text ?? "");
        const excerpt = text.length <= EXCERPT_LEN ? text : `${text.slice(0, EXCERPT_LEN - 1)}…`;
        return { chunk_id: cid, text_excerpt: excerpt };
      });

      return NextResponse.json({
        source: "neo4j-bolt",
        matchCount: chunks.length,
        chunks,
        subgraph,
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
