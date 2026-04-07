import { describe, expect, it } from "vitest";
import { buildFullKnowledgeGraph } from "./build-full-graph";

describe("buildFullKnowledgeGraph", () => {
  it("returns empty subgraph when all inputs are empty", () => {
    const g = buildFullKnowledgeGraph([], [], [], []);
    expect(g.nodes).toHaveLength(0);
    expect(g.edges).toHaveLength(0);
  });

  it("adds video, chunk, entity, channel nodes and logical edges", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T", channel_id: "ch1" }],
      [
        {
          chunk_id: "c1",
          video_id: "v1",
          start_sec: 0,
          end_sec: 2,
          mention_entities: ["e1"],
        },
      ],
      [{ entity_id: "e1", kind: "person", canonical_name: "Alice" }],
      [{ channel_id: "ch1", title: "Channel One" }],
    );
    const ids = g.nodes.map((n) => n.id).sort();
    expect(ids).toEqual(["Channel:ch1", "Entity:e1", "TranscriptChunk:c1", "Video:v1"]);
    const labels = new Map(g.nodes.map((n) => [n.id, n.label]));
    expect(labels.get("Video:v1")).toBe("T");
    expect(labels.get("TranscriptChunk:c1")).toBe("0.0s–2.0s");
    expect(labels.get("Entity:e1")).toBe("Alice");
    expect(labels.get("Channel:ch1")).toBe("Channel One");
    expect(g.edges).toEqual(
      expect.arrayContaining([
        { from: "Video:v1", to: "TranscriptChunk:c1", label: "HAS_CHUNK" },
        { from: "Video:v1", to: "Channel:ch1", label: "FROM_CHANNEL" },
        { from: "TranscriptChunk:c1", to: "Entity:e1", label: "MENTIONS" },
      ]),
    );
    expect(g.edges).toHaveLength(3);
  });

  it("deduplicates nodes by id", () => {
    const g = buildFullKnowledgeGraph(
      [
        { video_id: "v1", title: "A" },
        { video_id: "v1", title: "B" },
      ],
      [],
      [],
      [],
    );
    expect(g.nodes.filter((n) => n.id === "Video:v1")).toHaveLength(1);
  });

  it("uses video_id as video label when title is missing", () => {
    const g = buildFullKnowledgeGraph([{ video_id: "v1" }], [], [], []);
    expect(g.nodes[0].label).toBe("v1");
  });

  it("uses channel_id as channel label when title is missing", () => {
    const g = buildFullKnowledgeGraph([], [], [], [{ channel_id: "ch1" }]);
    expect(g.nodes[0].label).toBe("ch1");
  });

  it("skips videos and chunks without ids", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "", title: "x" }],
      [{ chunk_id: "", video_id: "v1" }],
      [],
      [],
    );
    expect(g.nodes).toHaveLength(0);
  });

  it("maps unknown entity kind to topic", () => {
    const g = buildFullKnowledgeGraph(
      [],
      [],
      [{ entity_id: "e1", kind: "weird", canonical_name: "W" }],
      [],
    );
    const n = g.nodes.find((x) => x.id === "Entity:e1");
    expect(n?.group).toBe("topic");
  });

  it("skips entities without entity_id", () => {
    const g = buildFullKnowledgeGraph([], [], [{ entity_id: "", kind: "topic" }], []);
    expect(g.nodes).toHaveLength(0);
  });

  it("preserves location and franchise entity kinds", () => {
    const g = buildFullKnowledgeGraph(
      [],
      [],
      [
        { entity_id: "l1", kind: "location", canonical_name: "L" },
        { entity_id: "f1", kind: "franchise", canonical_name: "F" },
      ],
      [],
    );
    expect(g.nodes.find((n) => n.id === "Entity:l1")?.group).toBe("location");
    expect(g.nodes.find((n) => n.id === "Entity:f1")?.group).toBe("franchise");
  });

  it("does not add HAS_CHUNK when video or chunk node missing", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T" }],
      [{ chunk_id: "c1", video_id: "v2", start_sec: 0, end_sec: 1 }],
      [],
      [],
    );
    expect(g.edges.filter((e) => e.label === "HAS_CHUNK")).toHaveLength(0);
  });

  it("does not add HAS_CHUNK when chunk has no video_id", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T" }],
      [{ chunk_id: "c1", video_id: "", start_sec: 0, end_sec: 1 }],
      [],
      [],
    );
    expect(g.edges.filter((e) => e.label === "HAS_CHUNK")).toHaveLength(0);
  });

  it("does not add HAS_CHUNK when the video node was not loaded", () => {
    const g = buildFullKnowledgeGraph(
      [],
      [{ chunk_id: "c1", video_id: "v1", start_sec: 0, end_sec: 1 }],
      [],
      [],
    );
    expect(g.nodes.map((n) => n.id)).toEqual(["TranscriptChunk:c1"]);
    expect(g.edges.filter((e) => e.label === "HAS_CHUNK")).toHaveLength(0);
  });

  it("does not add FROM_CHANNEL when video has no channel_id", () => {
    const g = buildFullKnowledgeGraph([{ video_id: "v1", title: "T", channel_id: "" }], [], [], []);
    expect(g.edges.filter((e) => e.label === "FROM_CHANNEL")).toHaveLength(0);
  });

  it("does not add FROM_CHANNEL when the channel node was not loaded", () => {
    const g = buildFullKnowledgeGraph([{ video_id: "v1", title: "T", channel_id: "ch1" }], [], [], []);
    expect(g.nodes.map((n) => n.id)).toEqual(["Video:v1"]);
    expect(g.edges.filter((e) => e.label === "FROM_CHANNEL")).toHaveLength(0);
  });

  it("skips mention pass when chunk_id is empty", () => {
    const g = buildFullKnowledgeGraph(
      [],
      [
        {
          chunk_id: "",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          mention_entities: ["e1"],
        },
      ],
      [{ entity_id: "e1", kind: "topic", canonical_name: "E" }],
      [],
    );
    expect(g.edges.filter((e) => e.label === "MENTIONS")).toHaveLength(0);
  });

  it("does not add MENTIONS when entity was not loaded", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T" }],
      [
        {
          chunk_id: "c1",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          mention_entities: ["missing"],
        },
      ],
      [],
      [],
    );
    expect(g.edges.filter((e) => e.label === "MENTIONS")).toHaveLength(0);
  });

  it("skips FROM_CHANNEL when channel node missing", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T", channel_id: "ch1" }],
      [],
      [],
      [],
    );
    expect(g.edges.filter((e) => e.label === "FROM_CHANNEL")).toHaveLength(0);
  });

  it("ignores non-array mention_entities", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T" }],
      [
        {
          chunk_id: "c1",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          mention_entities: "not-array",
        },
      ],
      [{ entity_id: "e1", kind: "topic", canonical_name: "E" }],
      [],
    );
    expect(g.edges.filter((e) => e.label === "MENTIONS")).toHaveLength(0);
  });

  it("skips channels without channel_id", () => {
    const g = buildFullKnowledgeGraph([], [], [], [{ channel_id: "", title: "x" }]);
    expect(g.nodes).toHaveLength(0);
  });

  it("skips empty strings in mention_entities", () => {
    const g = buildFullKnowledgeGraph(
      [{ video_id: "v1", title: "T" }],
      [
        {
          chunk_id: "c1",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          mention_entities: ["", "  ", "e1"],
        },
      ],
      [{ entity_id: "e1", kind: "topic", canonical_name: "E" }],
      [],
    );
    expect(g.edges.filter((e) => e.label === "MENTIONS")).toHaveLength(1);
  });
});
