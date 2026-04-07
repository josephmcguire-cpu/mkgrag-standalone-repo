import { beforeEach, describe, expect, it, vi } from "vitest";

const neoMocks = vi.hoisted(() => {
  const sessionRun = vi.fn();
  const sessionClose = vi.fn().mockResolvedValue(undefined);
  const driverClose = vi.fn().mockResolvedValue(undefined);
  const session = { run: sessionRun, close: sessionClose };
  const driver = { session: vi.fn(() => session), close: driverClose };
  return { sessionRun, sessionClose, driverClose, session, driver };
});

vi.mock("neo4j-driver", () => ({
  default: {
    isInt: vi.fn((v: unknown) => typeof v === "object" && v !== null && "toNumber" in v),
    isNode: vi.fn((v: unknown) => typeof v === "object" && v !== null && "properties" in v),
    int: vi.fn((n: number | string) => {
      const v = Math.trunc(Number(n));
      return { toNumber: () => v };
    }),
    driver: vi.fn(() => neoMocks.driver),
    auth: { basic: vi.fn(() => ({})) },
  },
}));

import neo4j from "neo4j-driver";
import { mergeGraphSubgraphs } from "@/lib/bolt-subgraph";
import { POST } from "./route";

describe("mergeGraphSubgraphs", () => {
  it("dedupes duplicate edges in one subgraph", () => {
    const sub = {
      nodes: [{ id: "A", label: "a", group: "chunk" }],
      edges: [
        { from: "A", to: "B", label: "E" },
        { from: "A", to: "B", label: "E" },
      ],
    };
    expect(mergeGraphSubgraphs([sub]).edges).toHaveLength(1);
  });

  it("dedupes nodes by id and edges by triple", () => {
    const a = {
      nodes: [
        { id: "Video:v1", label: "V", group: "video" },
        { id: "TranscriptChunk:c1", label: "c", group: "chunk" },
      ],
      edges: [{ from: "Video:v1", to: "TranscriptChunk:c1", label: "HAS_CHUNK" }],
    };
    const b = {
      nodes: [
        { id: "Video:v1", label: "V2", group: "video" },
        { id: "Entity:e1", label: "E", group: "topic" },
      ],
      edges: [
        { from: "Video:v1", to: "TranscriptChunk:c1", label: "HAS_CHUNK" },
        { from: "TranscriptChunk:c1", to: "Entity:e1", label: "MENTIONS" },
      ],
    };
    const m = mergeGraphSubgraphs([a, b]);
    expect(m.nodes).toHaveLength(3);
    expect(m.nodes.find((n) => n.id === "Video:v1")?.label).toBe("V");
    expect(m.edges).toHaveLength(2);
  });

  it("skips nodes with empty id", () => {
    const m = mergeGraphSubgraphs([
      { nodes: [{ id: "", label: "x", group: "chunk" }], edges: [] },
    ]);
    expect(m.nodes).toHaveLength(0);
  });

  it("treats null node id and null edge endpoints without throwing", () => {
    const m = mergeGraphSubgraphs([
      {
        nodes: [{ id: null as unknown as string, label: "x", group: "chunk" }],
        edges: [
          { from: null as unknown as string, to: "B", label: "L" },
          { from: "A", to: null as unknown as string, label: null as unknown as string },
        ],
      },
    ]);
    expect(m.nodes).toHaveLength(0);
    expect(m.edges).toHaveLength(2);
  });
});

describe("POST /api/graph/bolt-search", () => {
  const chunkNode = (chunk_id: string, text: string, mention: string[] = []) => ({
    properties: {
      chunk_id,
      video_id: "v1",
      start_sec: 0,
      end_sec: 1,
      dataset: "small",
      text,
      mention_entities: mention,
    },
  });

  beforeEach(() => {
    vi.unstubAllEnvs();
    vi.stubEnv("NEO4J_URI", "bolt://127.0.0.1:17687");
    vi.stubEnv("NEO4J_PASSWORD", "mkgraglocal");
    neoMocks.sessionRun.mockReset();
    neoMocks.driver.session.mockClear();
    neoMocks.driver.close.mockClear();
    neoMocks.session.close.mockClear();
    vi.mocked(neo4j.auth.basic).mockClear();
    vi.mocked(neo4j.driver).mockClear();
    vi.mocked(neo4j.int).mockClear();
    vi.mocked(neo4j.isNode).mockImplementation(
      (v: unknown) => typeof v === "object" && v !== null && "properties" in v,
    );
  });

  it("503 when NEO4J_URI missing", async () => {
    vi.unstubAllEnvs();
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ textQuery: "ab" }) }),
    );
    expect(res.status).toBe(503);
  });

  it("503 when NEO4J_PASSWORD empty and password auth expected", async () => {
    vi.stubEnv("NEO4J_PASSWORD", "");
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ textQuery: "ab" }) }),
    );
    expect(res.status).toBe(503);
    const j = (await res.json()) as { error?: string };
    expect(j.error).toContain("incomplete");
  });

  it("400 when textQuery too short", async () => {
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ textQuery: "a" }) }),
    );
    expect(res.status).toBe(400);
  });

  it("400 on invalid JSON", async () => {
    const res = await POST(new Request("http://x", { method: "POST", body: "not-json" }));
    expect(res.status).toBe(400);
  });

  it("400 when body is not a JSON object", async () => {
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify([1, 2]) }),
    );
    expect(res.status).toBe(400);
  });

  it("200 with empty subgraph when no chunk matches", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "nomatch", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { matchCount: number; subgraph: { nodes: unknown[] } };
    expect(j.matchCount).toBe(0);
    expect(j.subgraph.nodes).toHaveLength(0);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(1);
  });

  it("uses single-arg neo4j.driver when NEO4J_BOLT_AUTH_DISABLED=1", async () => {
    vi.stubEnv("NEO4J_BOLT_AUTH_DISABLED", "1");
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "ab", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://127.0.0.1:17687");
    expect(neo4j.auth.basic).not.toHaveBeenCalled();
  });

  it("200 merges chunk video and entity subgraphs", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          { get: (k: string) => (k === "c" ? chunkNode("chunkaaa1", "hello world", ["e1"]) : null) },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "v" ? { properties: { video_id: "v1", title: "T", dataset: "small" } } : null,
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "e" ? { properties: { entity_id: "e1", kind: "person", canonical_name: "Pat" } } : null,
          },
        ],
      });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "world", dataset: "small", limit: 5 }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as {
      matchCount: number;
      chunks: { chunk_id: string }[];
      subgraph: { nodes: { id: string }[] };
    };
    expect(j.matchCount).toBe(1);
    expect(j.chunks[0].chunk_id).toBe("chunkaaa1");
    const ids = j.subgraph.nodes.map((n) => n.id).sort();
    expect(ids).toContain("TranscriptChunk:chunkaaa1");
    expect(ids).toContain("Video:v1");
    expect(ids).toContain("Entity:e1");
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(3);
  });

  it("502 when Bolt throws", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce(new Error("bolt timeout"));
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ q: "xy" }) }),
    );
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toContain("bolt timeout");
  });

  it("200 skips null chunk props and uses short excerpt without ellipsis", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        { get: (k: string) => (k === "c" ? null : null) },
        {
          get: (k: string) =>
            k === "c"
              ? {
                  properties: {
                    chunk_id: "cshort",
                    video_id: "",
                    start_sec: 0,
                    end_sec: 1,
                    dataset: "small",
                    text: "hi",
                  },
                }
              : null,
        },
      ],
    });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "hi", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { chunks: { text_excerpt: string }[] };
    expect(j.chunks[0].text_excerpt).toBe("hi");
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(1);
  });

  it("502 maps non-Error Bolt failure to string detail", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce("not-an-error");
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ q: "xy" }) }),
    );
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toBe("not-an-error");
  });

  it("200 uses null video props when video_id not in map", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "c"
                ? {
                    properties: {
                      chunk_id: "cnomap",
                      video_id: "missing_vid",
                      start_sec: 0,
                      end_sec: 1,
                      dataset: "small",
                      text: "findme",
                    },
                  }
                : null,
          },
        ],
      })
      .mockResolvedValueOnce({ records: [] });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "find", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: { id: string }[] } };
    expect(j.subgraph.nodes.map((n) => n.id)).toEqual(["TranscriptChunk:cnomap"]);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(2);
  });

  it("200 maps null chunk_id and null text in excerpts", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) =>
            k === "c"
              ? {
                  properties: {
                    chunk_id: null,
                    video_id: "",
                    start_sec: 0,
                    end_sec: 1,
                    dataset: "small",
                    text: null,
                  },
                }
              : null,
        },
      ],
    });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "xx", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { chunks: { chunk_id: string; text_excerpt: string }[] };
    expect(j.chunks[0].chunk_id).toBe("");
    expect(j.chunks[0].text_excerpt).toBe("");
  });

  it("200 drops video rows with empty video_id and entity rows with empty entity_id", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "c"
                ? chunkNode("ce1", "mentions e1 e2", ["e1", "e2"])
                : null,
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "v" ? { properties: { video_id: "", title: "bad", dataset: "small" } } : null,
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "e" ? { properties: { entity_id: "e1", kind: "topic", canonical_name: "One" } } : null,
          },
          { get: (k: string) => (k === "e" ? { properties: { entity_id: "", canonical_name: "x" } } : null) },
        ],
      });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "mentions", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: { id: string }[] } };
    const entNodes = j.subgraph.nodes.filter((n) => String(n.id).startsWith("Entity:"));
    expect(entNodes.map((n) => n.id).sort()).toEqual(["Entity:e1"]);
  });

  it("200 truncates long text excerpts and skips non-array mention_entities", async () => {
    const longText = `${"w".repeat(190)}end`;
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "c"
                ? {
                    properties: {
                      chunk_id: "chunklong1",
                      video_id: "v9",
                      start_sec: 0,
                      end_sec: 1,
                      dataset: "small",
                      text: longText,
                      mention_entities: "not-an-array",
                    },
                  }
                : null,
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) =>
              k === "v" ? { properties: { video_id: "v9", title: "Nine", dataset: "small" } } : null,
          },
        ],
      });

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "www", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { chunks: { text_excerpt: string }[] };
    expect(j.chunks[0].text_excerpt.endsWith("…")).toBe(true);
    expect(j.chunks[0].text_excerpt.length).toBeLessThanOrEqual(181);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(2);
  });

  it("200 skips video and entity rows when propsFromNeoNode returns null", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [{ get: (k: string) => (k === "c" ? chunkNode("cskip", "hello skip", ["e1"]) : null) }],
      })
      .mockResolvedValueOnce({
        records: [{ get: (k: string) => (k === "v" ? { not_a: "node" } : null) }],
      })
      .mockResolvedValueOnce({
        records: [{ get: (k: string) => (k === "e" ? { not_a: "node" } : null) }],
      });
    vi.mocked(neo4j.isNode)
      .mockReturnValueOnce(true)
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(false);

    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ textQuery: "skip", dataset: "small" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: { id: string }[] } };
    expect(j.subgraph.nodes.map((n) => n.id)).toEqual(["TranscriptChunk:cskip"]);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(3);
  });

  it("502 when session.close throws", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    neoMocks.sessionClose.mockRejectedValueOnce(new Error("session close"));
    const res = await POST(
      new Request("http://x", { method: "POST", body: JSON.stringify({ textQuery: "ab" }) }),
    );
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toContain("session close");
  });
});
