import { describe, expect, it } from "vitest";
import { subgraphToFlow } from "./subgraph-to-flow";

describe("subgraphToFlow", () => {
  it("maps nodes and edges with defaults for missing fields", () => {
    const { nodes, edges } = subgraphToFlow({
      nodes: [{ id: "a", label: "A", group: "video" }, {}],
      edges: [{ from: "a", to: "b", label: "R" }, { from: "x", to: "y" }],
    });
    expect(nodes).toHaveLength(2);
    expect(nodes[0].id).toBe("a");
    expect(nodes[0].type).toBe("mkgrag");
    expect(nodes[1].id).toMatch(/^n1$/);
    expect(edges[0].source).toBe("a");
    expect(edges[0].label).toBe("R");
    expect(edges[1].label).toBe("");
  });

  it("treats non-string edge label as empty string", () => {
    const { edges } = subgraphToFlow({
      nodes: [{ id: "a" }],
      edges: [{ from: "a", to: "b", label: 99 as unknown as string }],
    });
    expect(edges[0].label).toBe("");
  });

  it("handles empty subgraph", () => {
    const { nodes, edges } = subgraphToFlow({ nodes: [], edges: [] });
    expect(nodes).toEqual([]);
    expect(edges).toEqual([]);
  });

  it("defaults missing edge endpoints to empty strings", () => {
    const { edges } = subgraphToFlow({
      nodes: [{ id: "a" }],
      edges: [{} as { from?: string; to?: string; label?: string }],
    });
    expect(edges[0].source).toBe("");
    expect(edges[0].target).toBe("");
  });
});
