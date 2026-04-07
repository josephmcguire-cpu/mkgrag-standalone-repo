import { describe, expect, it } from "vitest";
import { Neo4jError } from "neo4j-driver";

import {
  boltUpstreamErrorResponse,
  contextualUnauthorizedHints,
  isNeo4jUnauthorizedError,
  neo4jAuthFailurePayload,
  neo4jUnauthorizedJsonBody,
} from "./bolt-neo4j-errors";

describe("isNeo4jUnauthorizedError", () => {
  it("is true for Neo4jError with Security.Unauthorized code", () => {
    const e = new Neo4jError("nope", "Neo.ClientError.Security.Unauthorized");
    expect(isNeo4jUnauthorizedError(e)).toBe(true);
  });

  it("is false for other errors", () => {
    expect(isNeo4jUnauthorizedError(new Error("Neo.ClientError.Security.Unauthorized"))).toBe(false);
    expect(isNeo4jUnauthorizedError(new Neo4jError("x", "Neo.TransientError.Some.Other"))).toBe(false);
  });
});

describe("neo4jAuthFailurePayload", () => {
  it("includes code and hint", () => {
    const p = neo4jAuthFailurePayload("bad creds");
    expect(p.detail).toBe("bad creds");
    expect(p.code).toBe("neo4j_unauthorized");
    expect(p.hint).toContain("NEO4J_BOLT_AUTH_DISABLED");
  });
});

describe("contextualUnauthorizedHints", () => {
  it("adds password-required hint when Neo4j rejects scheme none", () => {
    const h = contextualUnauthorizedHints(
      "Unsupported authentication token, scheme 'none' is only allowed when auth is disabled.",
      {},
    );
    expect(h.length).toBe(1);
    expect(h[0]).toContain("NEO4J_BOLT_AUTH_DISABLED");
  });

  it("adds port hint for localhost:7687", () => {
    const h = contextualUnauthorizedHints("bad", {
      NEO4J_URI: "bolt://localhost:7687",
    });
    expect(h.some((x) => x.includes("17687"))).toBe(true);
  });

  it("adds password vs no-auth hint when password set and bolt flag off", () => {
    const h = contextualUnauthorizedHints("bad", {
      NEO4J_URI: "bolt://x:1",
      NEO4J_PASSWORD: "secret",
    });
    expect(h.some((x) => x.includes("NEO4J_AUTH=none"))).toBe(true);
  });
});

describe("neo4jUnauthorizedJsonBody", () => {
  it("omits hints when none apply", () => {
    const b = neo4jUnauthorizedJsonBody("x", { NEO4J_URI: "bolt://h:17687" });
    expect(Array.isArray((b as { hints?: unknown }).hints)).toBe(false);
  });

  it("includes hints when contextual rules match", () => {
    const b = neo4jUnauthorizedJsonBody("fail", {
      NEO4J_URI: "bolt://127.0.0.1:7687",
      NEO4J_PASSWORD: "p",
    }) as { hints?: string[] };
    expect(b.hints?.length).toBeGreaterThanOrEqual(2);
  });
});

describe("boltUpstreamErrorResponse", () => {
  it("maps Neo4j unauthorized to structured 502 JSON", async () => {
    const e = new Neo4jError("The client is unauthorized", "Neo.ClientError.Security.Unauthorized");
    const res = boltUpstreamErrorResponse(e);
    expect(res.status).toBe(502);
    const j = (await res.json()) as { code?: string; error?: string };
    expect(j.code).toBe("neo4j_unauthorized");
    expect(j.error).toContain("authentication failed");
  });

  it("maps generic errors to Bolt query failed", async () => {
    const res = boltUpstreamErrorResponse(new Error("timeout"));
    expect(res.status).toBe(502);
    const j = (await res.json()) as { error?: string; detail?: string };
    expect(j.error).toBe("Bolt query failed");
    expect(j.detail).toBe("timeout");
  });
});
