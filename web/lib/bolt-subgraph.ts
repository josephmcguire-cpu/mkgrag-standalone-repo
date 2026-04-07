import neo4j from "neo4j-driver";
import type { GraphSubgraph } from "./mkgrag-types";

export function plainValue(v: unknown): unknown {
  if (neo4j.isInt(v)) {
    return v.toNumber();
  }
  if (Array.isArray(v)) {
    return v.map((x) => plainValue(x));
  }
  return v;
}

export function plainProps(obj: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) {
    out[k] = plainValue(v);
  }
  return out;
}

export function propsFromNeoNode(node: unknown): Record<string, unknown> | null {
  if (!neo4j.isNode(node)) {
    return null;
  }
  return plainProps(node.properties as Record<string, unknown>);
}

/**
 * Ego-style neighborhood using business keys (no reliance on internal id()).
 * Matches MKGRAG vertex properties; demo seed has no graph edges, only properties.
 */
export function buildSubgraphFromBolt(
  chunkProps: Record<string, unknown>,
  videoProps: Record<string, unknown> | null,
  entityPropsList: Record<string, unknown>[],
): GraphSubgraph {
  const chunkId = String(chunkProps.chunk_id ?? "");
  const chunkNid = `TranscriptChunk:${chunkId}`;
  const startSec = Number(chunkProps.start_sec ?? 0);
  const endSec = Number(chunkProps.end_sec ?? 0);

  const nodes: Array<Record<string, unknown>> = [];
  const edges: Array<Record<string, unknown>> = [];

  nodes.push({
    id: chunkNid,
    label: `${startSec.toFixed(1)}s–${endSec.toFixed(1)}s`,
    group: "chunk",
    chunk_id: chunkId,
    start_sec: startSec,
    end_sec: endSec,
  });

  if (videoProps && videoProps.video_id) {
    const vid = String(videoProps.video_id);
    const vidNid = `Video:${vid}`;
    nodes.push({
      id: vidNid,
      label: String(videoProps.title ?? vid),
      group: "video",
      video_id: vid,
    });
    edges.push({ from: vidNid, to: chunkNid, label: "HAS_CHUNK" });
    const ch = String(videoProps.channel_id ?? "");
    if (ch) {
      const chNid = `Channel:${ch}`;
      nodes.push({
        id: chNid,
        label: ch,
        group: "channel",
        channel_id: ch,
      });
      edges.push({ from: vidNid, to: chNid, label: "FROM_CHANNEL" });
    }
  }

  for (const ep of entityPropsList) {
    const eid = String(ep.entity_id ?? "");
    if (!eid) {
      continue;
    }
    const kind = String(ep.kind ?? "topic");
    const entityGroup =
      kind === "person" || kind === "topic" || kind === "location" || kind === "franchise"
        ? kind
        : "topic";
    nodes.push({
      id: `Entity:${eid}`,
      label: String(ep.canonical_name ?? eid),
      group: entityGroup,
      entity_id: eid,
    });
    edges.push({ from: chunkNid, to: `Entity:${eid}`, label: "MENTIONS" });
  }

  return { nodes, edges };
}

/** Merge multiple Bolt-derived subgraphs (dedupe nodes by `id`, edges by from+to+label). */
export function mergeGraphSubgraphs(subs: GraphSubgraph[]): GraphSubgraph {
  const nodeMap = new Map<string, Record<string, unknown>>();
  const edgeSeen = new Set<string>();
  const edges: Array<Record<string, unknown>> = [];

  for (const sub of subs) {
    for (const n of sub.nodes) {
      const id = String(n.id ?? "");
      if (id && !nodeMap.has(id)) {
        nodeMap.set(id, n);
      }
    }
    for (const e of sub.edges) {
      const k = `${String(e.from ?? "")}|${String(e.to ?? "")}|${String(e.label ?? "")}`;
      if (!edgeSeen.has(k)) {
        edgeSeen.add(k);
        edges.push(e);
      }
    }
  }

  return { nodes: [...nodeMap.values()], edges };
}
