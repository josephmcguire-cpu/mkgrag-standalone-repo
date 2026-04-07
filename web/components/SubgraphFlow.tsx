"use client";

import { useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { GraphSubgraph } from "@/lib/mkgrag-types";
import { subgraphToFlow } from "@/lib/subgraph-to-flow";

const groupColor: Record<string, string> = {
  video: "#2563eb",
  chunk: "#16a34a",
  channel: "#9333ea",
  person: "#ea580c",
  topic: "#ca8a04",
  location: "#0891b2",
  franchise: "#db2777",
  default: "#64748b",
};

function MkgragNode({ data }: NodeProps) {
  const label = String((data as { label?: string }).label ?? "");
  const group = String((data as { group?: string }).group ?? "default");
  const bg = groupColor[group] ?? groupColor.default;
  return (
    <div
      className="rounded-md border border-slate-900 px-2 py-1.5 text-xs text-white shadow-sm"
      style={{ background: bg, maxWidth: 200 }}
    >
      <Handle type="target" position={Position.Left} className="!h-2 !w-2 !border-slate-600 !bg-white" />
      <span className="break-words">{label}</span>
      <Handle type="source" position={Position.Right} className="!h-2 !w-2 !border-slate-600 !bg-white" />
    </div>
  );
}

const nodeTypes = { mkgrag: MkgragNode };

function FlowInner({ sub }: { sub: GraphSubgraph }) {
  const { nodes: initialNodes, edges: initialEdges } = useMemo(
    () => subgraphToFlow(sub),
    [sub],
  );
  const [nodes, , onNodesChange] = useNodesState(initialNodes);
  const [edges, , onEdgesChange] = useEdgesState(initialEdges);

  return (
    <div className="h-[420px] w-full rounded-lg border border-zinc-200 bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
        attributionPosition="bottom-left"
      >
        <MiniMap />
        <Controls />
        <Background gap={16} />
      </ReactFlow>
    </div>
  );
}

export function SubgraphFlow({ sub }: { sub: GraphSubgraph }) {
  if (!sub.nodes.length) {
    return (
      <p className="text-sm text-zinc-500 dark:text-zinc-400">No nodes in this subgraph.</p>
    );
  }
  const flowKey = sub.nodes.map((n) => String(n.id ?? "")).join("|");
  return (
    <ReactFlowProvider key={flowKey}>
      <FlowInner sub={sub} />
    </ReactFlowProvider>
  );
}

/** React Flow graph from pre-built nodes/edges (e.g. Bolt API). */
export function RawFlowGraph({
  nodes,
  edges,
  heightClassName = "h-[420px]",
}: {
  nodes: Node[];
  edges: Edge[];
  /** Tailwind height classes for the viewport (e.g. tall panel for full-graph view). */
  heightClassName?: string;
}) {
  const [n, , onNodesChange] = useNodesState(nodes);
  const [e, , onEdgesChange] = useEdgesState(edges);
  if (!n.length) {
    return (
      <p className="text-sm text-zinc-500 dark:text-zinc-400">No graph data.</p>
    );
  }
  return (
    <ReactFlowProvider>
      <div
        className={`${heightClassName} w-full rounded-lg border border-zinc-200 bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900`}
      >
        <ReactFlow
          nodes={n}
          edges={e}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          fitView
          attributionPosition="bottom-left"
        >
          <MiniMap />
          <Controls />
          <Background gap={16} />
        </ReactFlow>
      </div>
    </ReactFlowProvider>
  );
}
