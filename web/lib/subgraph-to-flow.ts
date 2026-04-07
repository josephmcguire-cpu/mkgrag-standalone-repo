import type { Edge, Node } from "@xyflow/react";
import type { GraphSubgraph } from "./mkgrag-types";

/** Map FastAPI vis-style GraphSubgraph to React Flow nodes/edges (business-key ids preserved). */
export function subgraphToFlow(sub: GraphSubgraph): { nodes: Node[]; edges: Edge[] } {
  const col = 200;
  const row = 100;
  const nodes: Node[] = sub.nodes.map((n, i) => {
    const id = String(n.id ?? `n${i}`);
    const label = String(n.label ?? id);
    const group = String(n.group ?? "default");
    return {
      id,
      position: { x: (i % 4) * col, y: Math.floor(i / 4) * row },
      data: { label, group },
      type: "mkgrag",
    };
  });
  const edges: Edge[] = sub.edges.map((e, i) => {
    const source = String(e.from ?? "");
    const target = String(e.to ?? "");
    const label = typeof e.label === "string" ? e.label : "";
    return {
      id: `e-${i}-${source}-${target}`,
      source,
      target,
      label,
      data: { label },
    };
  });
  return { nodes, edges };
}
