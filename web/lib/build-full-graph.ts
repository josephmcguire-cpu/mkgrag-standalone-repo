import type { GraphSubgraph } from "./mkgrag-types";

/**
 * Build a vis-style subgraph for the whole MKGRAG dataset from Neo4j property maps.
 * Logical edges match the in-memory ego graph: HAS_CHUNK, FROM_CHANNEL, MENTIONS.
 */
export function buildFullKnowledgeGraph(
  videos: Record<string, unknown>[],
  chunks: Record<string, unknown>[],
  entities: Record<string, unknown>[],
  channels: Record<string, unknown>[],
): GraphSubgraph {
  const nodes: Array<Record<string, unknown>> = [];
  const edges: Array<Record<string, unknown>> = [];
  const nodeIds = new Set<string>();

  const addNode = (id: string, group: string, label: string, extra?: Record<string, unknown>) => {
    if (nodeIds.has(id)) {
      return;
    }
    nodeIds.add(id);
    const row: Record<string, unknown> = { id, label, group };
    if (extra) {
      Object.assign(row, extra);
    }
    nodes.push(row);
  };

  for (const v of videos) {
    const vid = String(v.video_id ?? "").trim();
    if (!vid) {
      continue;
    }
    addNode(`Video:${vid}`, "video", String(v.title ?? vid), { video_id: vid });
  }

  for (const ch of chunks) {
    const cid = String(ch.chunk_id ?? "").trim();
    if (!cid) {
      continue;
    }
    const startSec = Number(ch.start_sec ?? 0);
    const endSec = Number(ch.end_sec ?? 0);
    addNode(`TranscriptChunk:${cid}`, "chunk", `${startSec.toFixed(1)}s–${endSec.toFixed(1)}s`, {
      chunk_id: cid,
      start_sec: startSec,
      end_sec: endSec,
    });
  }

  for (const e of entities) {
    const eid = String(e.entity_id ?? "").trim();
    if (!eid) {
      continue;
    }
    const kind = String(e.kind ?? "topic");
    const safeKind =
      kind === "person" || kind === "topic" || kind === "location" || kind === "franchise" ? kind : "topic";
    addNode(`Entity:${eid}`, safeKind, String(e.canonical_name ?? eid), { entity_id: eid });
  }

  for (const c of channels) {
    const cid = String(c.channel_id ?? "").trim();
    if (!cid) {
      continue;
    }
    addNode(`Channel:${cid}`, "channel", String(c.title ?? cid), { channel_id: cid });
  }

  for (const ch of chunks) {
    const cid = String(ch.chunk_id ?? "").trim();
    const vid = String(ch.video_id ?? "").trim();
    if (!cid || !vid) {
      continue;
    }
    const chunkNid = `TranscriptChunk:${cid}`;
    const vidNid = `Video:${vid}`;
    if (nodeIds.has(chunkNid) && nodeIds.has(vidNid)) {
      edges.push({ from: vidNid, to: chunkNid, label: "HAS_CHUNK" });
    }
  }

  for (const v of videos) {
    const vid = String(v.video_id ?? "").trim();
    const chid = String(v.channel_id ?? "").trim();
    if (!vid || !chid) {
      continue;
    }
    const vidNid = `Video:${vid}`;
    const chNid = `Channel:${chid}`;
    if (nodeIds.has(vidNid) && nodeIds.has(chNid)) {
      edges.push({ from: vidNid, to: chNid, label: "FROM_CHANNEL" });
    }
  }

  for (const ch of chunks) {
    const cid = String(ch.chunk_id ?? "").trim();
    if (!cid) {
      continue;
    }
    const chunkNid = `TranscriptChunk:${cid}`;
    const midsRaw = ch.mention_entities;
    if (!Array.isArray(midsRaw)) {
      continue;
    }
    for (const m of midsRaw) {
      const eid = String(m).trim();
      if (!eid) {
        continue;
      }
      const en = `Entity:${eid}`;
      if (nodeIds.has(chunkNid) && nodeIds.has(en)) {
        edges.push({ from: chunkNid, to: en, label: "MENTIONS" });
      }
    }
  }

  return { nodes, edges };
}
