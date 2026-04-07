import { beforeEach, describe, expect, it, vi } from "vitest";

const neoMocks = vi.hoisted(() => ({
  driver: { close: vi.fn() },
}));

vi.mock("neo4j-driver", () => ({
  default: {
    driver: vi.fn(() => neoMocks.driver),
    auth: { basic: vi.fn((u: string, p: string) => ({ scheme: "basic", principal: u, credentials: p })) },
  },
}));

import neo4j from "neo4j-driver";
import { createBoltDriver, isNeo4jBoltAuthDisabledFromEnv } from "./bolt-driver";

describe("isNeo4jBoltAuthDisabledFromEnv", () => {
  it("is false when unset", () => {
    expect(isNeo4jBoltAuthDisabledFromEnv({})).toBe(false);
  });

  it("is true for 1 true yes on (case-insensitive)", () => {
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: "1" })).toBe(true);
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: "TRUE" })).toBe(true);
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: " yes " })).toBe(true);
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: "On" })).toBe(true);
  });

  it("is false for other strings", () => {
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: "0" })).toBe(false);
    expect(isNeo4jBoltAuthDisabledFromEnv({ NEO4J_BOLT_AUTH_DISABLED: "no" })).toBe(false);
  });
});

describe("createBoltDriver", () => {
  beforeEach(() => {
    vi.mocked(neo4j.driver).mockClear();
    vi.mocked(neo4j.auth.basic).mockClear();
  });

  it("calls neo4j.driver with uri only when auth disabled", () => {
    createBoltDriver("bolt://h:1", "neo4j", "x", { NEO4J_BOLT_AUTH_DISABLED: "1" });
    expect(neo4j.driver).toHaveBeenCalledTimes(1);
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://h:1");
    expect(neo4j.auth.basic).not.toHaveBeenCalled();
  });

  it("calls neo4j.driver with basic auth when not disabled", () => {
    createBoltDriver("bolt://h:1", "neo4j", "secret", {});
    expect(neo4j.driver).toHaveBeenCalledTimes(1);
    expect(neo4j.auth.basic).toHaveBeenCalledWith("neo4j", "secret");
    expect(neo4j.driver).toHaveBeenCalledWith("bolt://h:1", {
      scheme: "basic",
      principal: "neo4j",
      credentials: "secret",
    });
  });
});
