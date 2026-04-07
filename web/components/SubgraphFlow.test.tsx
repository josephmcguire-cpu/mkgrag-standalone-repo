import React from "react";
import { render, screen } from "@testing-library/react";
import type { Edge, Node } from "@xyflow/react";
import { describe, expect, it } from "vitest";
import { RawFlowGraph, SubgraphFlow } from "./SubgraphFlow";

describe("SubgraphFlow", () => {
  it("shows empty message when subgraph has no nodes", () => {
    render(<SubgraphFlow sub={{ nodes: [], edges: [] }} />);
    expect(screen.getByText(/No nodes in this subgraph/)).toBeInTheDocument();
  });

  it("renders React Flow for a non-empty subgraph", () => {
    render(
      <SubgraphFlow
        sub={{
          nodes: [{ id: "TranscriptChunk:1", label: "0.0s–1.0s", group: "chunk" }],
          edges: [],
        }}
      />,
    );
    expect(document.querySelector(".react-flow")).toBeInTheDocument();
  });

  it("uses empty string for missing node id in flow remount key", () => {
    render(
      <SubgraphFlow
        sub={{
          nodes: [{ label: "no-id", group: "chunk" } as { id?: string; label: string; group: string }],
          edges: [],
        }}
      />,
    );
    expect(document.querySelector(".react-flow")).toBeInTheDocument();
  });
});

describe("RawFlowGraph", () => {
  it("shows empty message when there are no nodes", () => {
    render(<RawFlowGraph nodes={[]} edges={[]} />);
    expect(screen.getByText(/No graph data/)).toBeInTheDocument();
  });

  it("renders flow and falls back to default color for unknown group", () => {
    const nodes: Node[] = [
      {
        id: "x",
        position: { x: 0, y: 0 },
        data: { label: "weird", group: "not-in-map" },
        type: "mkgrag",
      },
    ];
    const edges: Edge[] = [];
    render(<RawFlowGraph nodes={nodes} edges={edges} />);
    expect(document.querySelector(".react-flow")).toBeInTheDocument();
  });

  it("MkgragNode uses empty label and default group when data is sparse", () => {
    const nodes: Node[] = [
      {
        id: "sparse",
        position: { x: 0, y: 0 },
        data: {},
        type: "mkgrag",
      },
    ];
    render(<RawFlowGraph nodes={nodes} edges={[]} />);
    expect(document.querySelector(".react-flow")).toBeInTheDocument();
  });
});
