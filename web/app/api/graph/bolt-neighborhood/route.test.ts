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
    driver: vi.fn(() => neoMocks.driver),
    auth: { basic: vi.fn(() => ({})) },
  },
}));

import neo4j from "neo4j-driver";
import {
  buildSubgraphFromBolt,
  plainProps,
  plainValue,
  propsFromNeoNode,
} from "@/lib/bolt-subgraph";
import { POST } from "./route";

describe("bolt-subgraph helpers", () => {
  it("plainValue unwraps neo4j-like int", () => {
    expect(plainValue({ toNumber: () => 42 })).toBe(42);
  });

  it("plainValue uses isInt branch before array check", () => {
    vi.mocked(neo4j.isInt).mockReturnValueOnce(true);
    expect(plainValue({ toNumber: () => 99 })).toBe(99);
    vi.mocked(neo4j.isInt).mockImplementation(
      (v: unknown) => typeof v === "object" && v !== null && "toNumber" in v,
    );
  });

  it("plainValue maps arrays recursively", () => {
    expect(plainValue(["a", { toNumber: () => 1 }])).toEqual(["a", 1]);
  });

  it("plainProps applies plainValue to each key", () => {
    const o = plainProps({ x: 1, y: { toNumber: () => 2 } });
    expect(o).toEqual({ x: 1, y: 2 });
  });

  it("propsFromNeoNode returns null when not a node", () => {
    vi.mocked(neo4j.isNode).mockReturnValueOnce(false);
    expect(propsFromNeoNode({})).toBeNull();
    vi.mocked(neo4j.isNode).mockImplementation(
      (v: unknown) => typeof v === "object" && v !== null && "properties" in v,
    );
  });

  it("propsFromNeoNode maps properties", () => {
    const n = { properties: { chunk_id: "id123456", start_sec: { toNumber: () => 3 } } };
    expect(propsFromNeoNode(n)).toEqual({ chunk_id: "id123456", start_sec: 3 });
  });

  it("buildSubgraphFromBolt chunk only", () => {
    const g = buildSubgraphFromBolt({ chunk_id: "abc12345", start_sec: 0, end_sec: 1.2 }, null, []);
    expect(g.nodes).toHaveLength(1);
    expect(g.edges).toHaveLength(0);
  });

  it("buildSubgraphFromBolt with video and channel", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345", start_sec: 0, end_sec: 1 },
      { video_id: "v1", title: "T", channel_id: "ch1" },
      [],
    );
    expect(g.nodes.map((x) => x.id)).toEqual(["TranscriptChunk:abc12345", "Video:v1", "Channel:ch1"]);
    expect(g.edges).toHaveLength(2);
  });

  it("buildSubgraphFromBolt skips empty entity id and maps unknown kind to topic", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345", start_sec: 0, end_sec: 1 },
      null,
      [
        { entity_id: "", canonical_name: "x" },
        { entity_id: "e1", kind: "alien", canonical_name: "E" },
      ],
    );
    const entNodes = g.nodes.filter((n) => String(n.id).startsWith("Entity:"));
    expect(entNodes).toHaveLength(1);
    expect(entNodes[0].group).toBe("topic");
  });

  it("buildSubgraphFromBolt entity kinds person and location", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345", start_sec: 0, end_sec: 1 },
      null,
      [
        { entity_id: "p1", kind: "person", canonical_name: "P" },
        { entity_id: "l1", kind: "location", canonical_name: "L" },
      ],
    );
    const groups = g.nodes.filter((n) => String(n.id).startsWith("Entity:")).map((n) => n.group);
    expect(groups).toEqual(["person", "location"]);
  });

  it("buildSubgraphFromBolt franchise entity and skips video without video_id", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345", start_sec: 0, end_sec: 1 },
      { video_id: "", title: "ignored" },
      [{ entity_id: "f1", kind: "franchise", canonical_name: "F" }],
    );
    expect(g.nodes.map((n) => n.id)).toEqual(["TranscriptChunk:abc12345", "Entity:f1"]);
    const fr = g.nodes.find((n) => String(n.id) === "Entity:f1");
    expect(fr?.group).toBe("franchise");
  });

  it("buildSubgraphFromBolt video uses video_id as label when title missing", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345", start_sec: 0, end_sec: 1 },
      { video_id: "vid99" },
      [],
    );
    const v = g.nodes.find((n) => String(n.id) === "Video:vid99");
    expect(v?.label).toBe("vid99");
  });

  it("buildSubgraphFromBolt defaults missing time bounds and entity fields", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: "abc12345" } as Record<string, unknown>,
      null,
      [{ entity_id: "eonly" } as Record<string, unknown>],
    );
    const ent = g.nodes.find((n) => String(n.id) === "Entity:eonly");
    expect(ent?.label).toBe("eonly");
    expect(ent?.group).toBe("topic");
    const chunk = g.nodes.find((n) => String(n.id) === "TranscriptChunk:abc12345");
    expect(chunk?.label).toContain("0.0s");
  });

  it("buildSubgraphFromBolt treats null chunk_id and null entity_id as empty", () => {
    const g = buildSubgraphFromBolt(
      { chunk_id: null, start_sec: 1, end_sec: 2 } as Record<string, unknown>,
      null,
      [{ entity_id: null } as Record<string, unknown>],
    );
    expect(g.nodes).toHaveLength(1);
    expect(String(g.nodes[0].id)).toBe("TranscriptChunk:");
  });
});

describe("POST /api/graph/bolt-neighborhood", () => {
  const chunkNode = {
    properties: {
      chunk_id: "chunkid01",
      video_id: "v1",
      start_sec: 0,
      end_sec: 2,
      dataset: "small",
      mention_entities: ["e1"],
    },
  };
  const videoNode = {
    properties: { video_id: "v1", title: "Vid", channel_id: "", dataset: "small" },
  };
  const entityNode = { properties: { entity_id: "e1", kind: "topic", canonical_name: "E1" } };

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
  });

  it("503 when NEO4J_URI missing", async () => {
    vi.unstubAllEnvs();
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ chunkId: "12345678" }) });
    const res = await POST(req);
    expect(res.status).toBe(503);
  });

  it("uses single-arg neo4j.driver when NEO4J_BOLT_AUTH_DISABLED=1", async () => {
    vi.stubEnv("NEO4J_BOLT_AUTH_DISABLED", "1");
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) =>
            k === "chunk"
              ? { properties: { chunk_id: "1234567890", video_id: "v1", dataset: "small" } }
              : k === "video"
                ? null
                : null,
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "1234567890", dataset: "small" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://127.0.0.1:17687");
    expect(neo4j.auth.basic).not.toHaveBeenCalled();
  });

  it("503 when NEO4J_URI is empty after trim", async () => {
    vi.stubEnv("NEO4J_URI", "   ");
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ chunkId: "12345678" }) });
    const res = await POST(req);
    expect(res.status).toBe(503);
  });

  it("503 when NEO4J_URI is only whitespace", async () => {
    vi.stubEnv("NEO4J_URI", "  \t  ");
    const req = new Request("http://x", { method: "POST", body: JSON.stringify({ chunkId: "12345678" }) });
    const res = await POST(req);
    expect(res.status).toBe(503);
  });

  it("400 on invalid JSON", async () => {
    const req = new Request("http://x", { method: "POST", body: "not-json" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when JSON body is null", async () => {
    const req = new Request("http://x", { method: "POST", body: "null" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when JSON body is an array", async () => {
    const req = new Request("http://x", { method: "POST", body: "[]" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when JSON body is a non-object primitive", async () => {
    const req = new Request("http://x", { method: "POST", body: "42" });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when chunkId too short", async () => {
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "short" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("400 when chunkId is only whitespace after trim", async () => {
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "       " }),
    });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("accepts numeric chunkId in JSON body", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "12345678901",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: 12_345_678_901 }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
  });

  it("trims chunkId before query", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "trimchunk1",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "  trimchunk1  " }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledWith(
      expect.stringContaining("chunk_id"),
      expect.objectContaining({ chunkId: "trimchunk1", dataset: "small" }),
    );
  });

  it("passes dataset from body and coerces invalid values to small", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "medchunk01",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "medium",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "medchunk01", dataset: "medium" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledWith(
      expect.stringContaining("c.dataset"),
      expect.objectContaining({ chunkId: "medchunk01", dataset: "medium" }),
    );

    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "fallback01",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "fallback01", dataset: "not-a-dataset" }),
      }),
    );
    expect(neoMocks.sessionRun).toHaveBeenLastCalledWith(
      expect.any(String),
      expect.objectContaining({ dataset: "small" }),
    );
  });

  it("404 when no records", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({ records: [] });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "12345678" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(404);
  });

  it("500 when chunk is not a neo4j node shape", async () => {
    vi.mocked(neo4j.isNode).mockReturnValueOnce(false);
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [{ get: (k: string) => (k === "chunk" ? {} : null) }],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "12345678" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(500);
    vi.mocked(neo4j.isNode).mockImplementation(
      (v: unknown) => typeof v === "object" && v !== null && "properties" in v,
    );
  });

  it("200 success with entities query", async () => {
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) => {
              if (k === "chunk") return chunkNode;
              if (k === "video") return videoNode;
              return null;
            },
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [{ get: () => entityNode }],
      });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "chunkid01" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: unknown[] }; source: string };
    expect(j.source).toBe("neo4j-bolt");
    expect(j.subgraph.nodes.length).toBeGreaterThan(0);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(2);
  });

  it("200 when mention_entities is not an array skips entity query", async () => {
    const chunkBadMids = {
      properties: {
        chunk_id: "chunkid03",
        video_id: "v1",
        start_sec: 0,
        end_sec: 1,
        dataset: "small",
        mention_entities: "not-an-array",
      },
    };
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") return chunkBadMids;
            if (k === "video") return null;
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "chunkid03" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(1);
  });

  it("200 with empty mention_entities skips second query", async () => {
    const chunkOnly = {
      properties: {
        chunk_id: "chunkid02",
        video_id: "v1",
        start_sec: 0,
        end_sec: 1,
        dataset: "small",
        mention_entities: [],
      },
    };
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") return chunkOnly;
            if (k === "video") return null;
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "chunkid02" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neoMocks.sessionRun).toHaveBeenCalledTimes(1);
  });

  it("502 when driver throws", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce(new Error("bolt down"));
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "12345678" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toContain("bolt down");
  });

  it("502 when session.run rejects a non-Error", async () => {
    neoMocks.sessionRun.mockRejectedValueOnce("plain-fail");
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "12345678" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toBe("plain-fail");
  });

  it("503 when NEO4J_PASSWORD is empty and password auth is expected", async () => {
    vi.stubEnv("NEO4J_PASSWORD", "");
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "12345678" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(503);
    const j = (await res.json()) as { error?: string };
    expect(j.error).toContain("incomplete");
  });

  it("uses default neo4j user with no password when NEO4J_BOLT_AUTH_DISABLED=1", async () => {
    vi.stubEnv("NEO4J_BOLT_AUTH_DISABLED", "1");
    vi.stubEnv("NEO4J_USER", "   ");
    vi.stubEnv("NEO4J_PASSWORD", "");
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "idblank01",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    const req = new Request("http://x", {
      method: "POST",
      body: JSON.stringify({ chunkId: "idblank01" }),
    });
    const res = await POST(req);
    expect(res.status).toBe(200);
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://127.0.0.1:17687");
    expect(neo4j.auth.basic).not.toHaveBeenCalled();
  });

  it("uses default database when NEO4J_DATABASE is blank after trim", async () => {
    vi.stubEnv("NEO4J_DATABASE", "   ");
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "dbdef001",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "dbdef001" }),
      }),
    );
    expect(neoMocks.driver.session).toHaveBeenCalledWith({ database: "neo4j" });
  });

  it("trims Bolt user and database from env", async () => {
    vi.stubEnv("NEO4J_USER", "  admin  ");
    vi.stubEnv("NEO4J_PASSWORD", "secret");
    vi.stubEnv("NEO4J_DATABASE", "  otherdb  ");
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "idtrim01",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "idtrim01" }),
      }),
    );
    expect(neo4j.auth.basic).toHaveBeenCalledWith("admin", "secret");
    expect(neoMocks.driver.session).toHaveBeenCalledWith({ database: "otherdb" });
  });

  it("502 when session.close fails after successful run", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "closefail1",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    neoMocks.session.close.mockRejectedValueOnce(new Error("close failed"));
    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "closefail1" }),
      }),
    );
    expect(res.status).toBe(502);
    const j = (await res.json()) as { detail: string };
    expect(j.detail).toContain("close failed");
    neoMocks.session.close.mockResolvedValue(undefined);
  });

  it("still returns 200 when driver.close fails in finally", async () => {
    neoMocks.sessionRun.mockResolvedValueOnce({
      records: [
        {
          get: (k: string) => {
            if (k === "chunk") {
              return {
                properties: {
                  chunk_id: "drivercl01",
                  start_sec: 0,
                  end_sec: 1,
                  dataset: "small",
                },
              };
            }
            return null;
          },
        },
      ],
    });
    neoMocks.driver.close.mockRejectedValueOnce(new Error("driver close failed"));
    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "drivercl01" }),
      }),
    );
    expect(res.status).toBe(200);
    neoMocks.driver.close.mockResolvedValue(undefined);
  });

  it("filters empty mention ids and drops non-node entity rows", async () => {
    const chunkMids = {
      properties: {
        chunk_id: "chunkmids1",
        video_id: "v1",
        start_sec: 0,
        end_sec: 1,
        dataset: "small",
        mention_entities: ["e1", "", "e2"],
      },
    };
    neoMocks.sessionRun
      .mockResolvedValueOnce({
        records: [
          {
            get: (k: string) => {
              if (k === "chunk") return chunkMids;
              if (k === "video") return null;
              return null;
            },
          },
        ],
      })
      .mockResolvedValueOnce({
        records: [
          { get: () => ({}) },
          { get: () => ({ properties: { entity_id: "e2", kind: "topic", canonical_name: "E2" } }) },
        ],
      });
    const res = await POST(
      new Request("http://x", {
        method: "POST",
        body: JSON.stringify({ chunkId: "chunkmids1" }),
      }),
    );
    expect(res.status).toBe(200);
    const j = (await res.json()) as { subgraph: { nodes: { id: string }[] } };
    expect(j.subgraph.nodes.some((n) => String(n.id).includes("e2"))).toBe(true);
  });
});
