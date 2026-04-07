import React from "react";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BoltFlow } from "./GraphRagExplorer";

describe("BoltFlow", () => {
  it("builds flow key when subgraph nodes omit id", () => {
    render(
      <BoltFlow
        subgraph={{
          nodes: [{ label: "L", group: "chunk" } as { id?: string; label: string; group: string }],
          edges: [],
        }}
        chunkKey="ckey"
      />,
    );
    expect(document.querySelector(".react-flow")).toBeInTheDocument();
  });

});
