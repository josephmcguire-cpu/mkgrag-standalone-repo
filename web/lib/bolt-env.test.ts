import { describe, expect, it } from "vitest";

import { boltConnectPreflightResponse, resolveBoltEnv } from "./bolt-env";

describe("resolveBoltEnv", () => {
  it("parses uri user password database and auth flag", () => {
    const r = resolveBoltEnv({
      NEO4J_URI: "  bolt://x:1  ",
      NEO4J_USER: "  u ",
      NEO4J_PASSWORD: "p",
      NEO4J_DATABASE: "  db ",
      NEO4J_BOLT_AUTH_DISABLED: "1",
    });
    expect(r).toEqual({
      uri: "bolt://x:1",
      user: "u",
      password: "p",
      database: "db",
      authDisabled: true,
    });
  });
});

describe("boltConnectPreflightResponse", () => {
  it("returns 503 when uri missing", () => {
    const res = boltConnectPreflightResponse({
      uri: "",
      user: "neo4j",
      password: "x",
      database: "neo4j",
      authDisabled: false,
    });
    expect(res).not.toBeNull();
    expect(res!.status).toBe(503);
  });

  it("returns 503 when password empty and auth required", () => {
    const res = boltConnectPreflightResponse({
      uri: "bolt://h:1",
      user: "neo4j",
      password: "",
      database: "neo4j",
      authDisabled: false,
    });
    expect(res).not.toBeNull();
    expect(res!.status).toBe(503);
  });

  it("allows empty password when auth disabled", () => {
    expect(
      boltConnectPreflightResponse({
        uri: "bolt://h:1",
        user: "neo4j",
        password: "",
        database: "neo4j",
        authDisabled: true,
      }),
    ).toBeNull();
  });

  it("allows whitespace-only password when auth disabled", () => {
    expect(
      boltConnectPreflightResponse({
        uri: "bolt://h:1",
        user: "neo4j",
        password: "   ",
        database: "neo4j",
        authDisabled: true,
      }),
    ).toBeNull();
  });
});
