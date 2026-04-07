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
import { POST } from "./route";

function recordProps(props: Record<string, unknown>) {
  return {
    records: [{ get: (k: string) => (k === "props" ? props : null) }],
  };
}

function recordEntity(properties: Record<string, unknown>) {
  return {
    records: [
      {
        get: (k: string) =>
          k === "entity" ? { properties } : null,
      },
    ],
  };
}

describe("POST /api/graph/bolt-full-graph", () => {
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
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(503);
  });

  it("503 when NEO4J_PASSWORD empty and password auth expected", async () => {
    vi.stubEnv("NEO4J_PASSWORD", "");
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(503);
    const j = (await res.json()) as { error?: string };
    expect(j.error).toContain("incomplete");
  });

  it("uses single-arg neo4j.driver when NEO4J_BOLT_AUTH_DISABLED=1", async () => {
    vi.stubEnv("NEO4J_BOLT_AUTH_DISABLED", "1");
    neoMocks.sessionRun.mockResolvedValue({ records: [] });
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://127.0.0.1:17687");
    expect(neo4j.auth.basic).not.toHaveBeenCalled();
  });

  it("400 on invalid JSON", async () => {
    const req = new Request("http://x", { method: "POST", body: "not-json" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when body is not a plain object", async () => {
    const req = new Request("http://x", { method: "POST", body: "[]" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("502 when session.run throws", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce(new Error("bolt down"));
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail?: string };
    expect(j.detail).toContain("bolt down");
  });

  it("502 when session.run throws a non-Error value", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce("offline");
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail?: string };
    expect(j.detail).toBe("offline");
  });

  it("502 when session.close throws after queries", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] }).mockResolvedValueOnce({ records: [] });
    neoMocks.sessionClose.mockRejectedValueOnce(new Error("close failed"));
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail?: string };
    expect(j.detail).toContain("close failed");
  });

  it("200 with empty videos and chunks", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: unknown[] }; stats: { nodes: number } };
    expect(j.subgraph.nodes).toHaveLength(0);
    expect(j.stats.nodes).toBe(0);
  });

  it("200 builds subgraph with video, chunk, entity, channel", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce(
        recordProps({ video_id: "v1", title: "Vid", channel_id: "ch1", dataset: "small" }),
      )
      .mockResolvedValueOnce(
        recordProps({
          chunk_id: "chunkid01",
          video_id: "v1",
          start_sec: 0,
          end_sec: 2,
          dataset: "small",
          mention_entities: ["e1"],
        }),
      )
      .mockResolvedValueOnce(recordEntity({ entity_id: "e1", kind: "topic", canonical_name: "E1" }))
      .mockResolvedValueOnce(recordProps({ channel_id: "ch1", title: "Channel" }));

    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as {
      subgraph: { nodes: { id: string }[]; edges: unknown[] };
      truncated: boolean;
      limitPerLabel: number;
      source: string;
    };
    expect(j.source).toBe("neo4j-bolt");
    expect(j.limitPerLabel).toBe(2000);
    expect(j.truncated).toBe(false);
    expect(j.subgraph.nodes.map((n) => n.id).sort()).toEqual([
      "Channel:ch1",
      "Entity:e1",
      "TranscriptChunk:chunkid01",
      "Video:v1",
    ]);
    expect(j.subgraph.edges.length).toBeGreaterThan(0);
  });

  it("skips channel query when no channel_id on videos", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce(recordProps({ video_id: "v1", title: "Vid", dataset: "small" }))
      .mockResolvedValueOnce(
        recordProps({
          chunk_id: "chunkid02",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          dataset: "small",
        }),
      );

    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(2);
  });

  it("respects limitPerLabel from body", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({ records: [] })
      .mockResolvedValueOnce({ records: [] });

    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ dataset: "medium", limitPerLabel: 50 }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as { limitPerLabel: number };
    expect(j.limitPerLabel).toBe(50);
    expect(neo4j.int).toHaveBeenCalledWith(50);
    const p0 = neoMocks.sessionRun.mock.calls[0][1] as { cap: { toNumber: () => number } };
    expect(p0.cap.toNumber()).toBe(50);
  });

  it("batches entity loads when mention list exceeds ENTITY_BATCH", async () => {
    const ids = Array.from({ length: 401 }, (_, i) => `e${i}`);
    neoMocks.sessionRun
      .mockResolvedValueOnce({ records: [] })
      .mockResolvedValueOnce(
        recordProps({
          chunk_id: "chunkid03",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          dataset: "small",
          mention_entities: ids,
        }),
      );
    const batch1 = {
      records: Array.from({ length: 400 }, (_, i) => ({
        get: (k: string) =>
          k === "entity"
            ? { properties: { entity_id: `e${i}`, kind: "topic", canonical_name: `E${i}` } }
            : null,
      })),
    };
    const batch2 = {
      records: [
        {
          get: (k: string) =>
            k === "entity"
              ? { properties: { entity_id: "e400", kind: "topic", canonical_name: "E400" } }
              : null,
        },
      ],
    };
    neoMocks.sessionRun.mockResolvedValueOnce(batch1).mockResolvedValueOnce(batch2);

    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(4);
  });

  it("drops entity rows that are not Neo4j nodes and marks truncated", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({ records: [] })
      .mockResolvedValueOnce(
        recordProps({
          chunk_id: "chunkid04",
          video_id: "v1",
          start_sec: 0,
          end_sec: 1,
          dataset: "small",
          mention_entities: ["e1"],
        }),
      )
      .mockResolvedValueOnce({
        records: [{ get: (k: string) => (k === "entity" ? {} : null) }],
      });

    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ dataset: "small" }) });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as { truncated: boolean; stats: { entities: number } };
    expect(j.stats.entities).toBe(0);
    expect(j.truncated).toBe(true);
  });

  it("sets truncated when video cap is reached", async () => {
    const manyVideos = Array.from({ length: 3 }, (_, i) => ({
      video_id: `v${i}`,
      title: `T${i}`,
      dataset: "small",
    }));
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: manyVideos.map((p) => ({
          get: (k: string) => (k === "props" ? p : null),
        })),
      })
      .mockResolvedValueOnce({ records: [] });

    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ dataset: "small", limitPerLabel: 2 }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as { truncated: boolean };
    expect(j.truncated).toBe(true);
  });
});
