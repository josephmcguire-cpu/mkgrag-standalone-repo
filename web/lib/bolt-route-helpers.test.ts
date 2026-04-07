import { describe, expect, it, vi } from "vitest";
import {
  chunkIdFromBoltNeighborhoodBody,
  closeNeo4jDriverSafely,
  datasetFromBoltNeighborhoodBody,
  fullGraphCapsFromBody,
  isBoltFullGraphJsonObject,
  isBoltNeighborhoodJsonObject,
  isBoltSearchJsonObject,
  limitFromBoltSearchBody,
  textQueryFromBoltSearchBody,
} from "./bolt-route-helpers";

describe("isBoltNeighborhoodJsonObject", () => {
  it("accepts plain objects", () => {
    const o = { a: 1 };
    expect(isBoltNeighborhoodJsonObject(o)).toBe(true);
    expect(isBoltNeighborhoodJsonObject(o) && o.a).toBe(1);
  });

  it("rejects null", () => {
    expect(isBoltNeighborhoodJsonObject(null)).toBe(false);
  });

  it("rejects arrays", () => {
    expect(isBoltNeighborhoodJsonObject([])).toBe(false);
  });

  it("rejects non-object primitives", () => {
    expect(isBoltNeighborhoodJsonObject(undefined)).toBe(false);
    expect(isBoltNeighborhoodJsonObject(1)).toBe(false);
    expect(isBoltNeighborhoodJsonObject("x")).toBe(false);
    expect(isBoltNeighborhoodJsonObject(true)).toBe(false);
  });
});

describe("chunkIdFromBoltNeighborhoodBody", () => {
  it("coerces missing chunkId to empty trimmed string", () => {
    expect(chunkIdFromBoltNeighborhoodBody({})).toBe("");
  });

  it("uses nullish coalescing for null chunkId", () => {
    expect(chunkIdFromBoltNeighborhoodBody({ chunkId: null })).toBe("");
  });

  it("stringifies numbers and trims whitespace", () => {
    expect(chunkIdFromBoltNeighborhoodBody({ chunkId: 12345678 })).toBe("12345678");
    expect(chunkIdFromBoltNeighborhoodBody({ chunkId: "  abcdefgh  " })).toBe("abcdefgh");
  });

  it("keeps non-nullish chunkId values", () => {
    expect(chunkIdFromBoltNeighborhoodBody({ chunkId: "unchanged" })).toBe("unchanged");
  });
});

describe("datasetFromBoltNeighborhoodBody", () => {
  it("returns small for missing dataset", () => {
    expect(datasetFromBoltNeighborhoodBody({})).toBe("small");
  });

  it("parses valid dataset strings", () => {
    expect(datasetFromBoltNeighborhoodBody({ dataset: "medium" })).toBe("medium");
    expect(datasetFromBoltNeighborhoodBody({ dataset: "CATALOG" })).toBe("catalog");
  });

  it("falls back to small for invalid dataset", () => {
    expect(datasetFromBoltNeighborhoodBody({ dataset: "nope" })).toBe("small");
  });
});

describe("bolt search body helpers", () => {
  it("isBoltSearchJsonObject mirrors neighborhood object check", () => {
    expect(isBoltSearchJsonObject({ q: "ab" })).toBe(true);
    expect(isBoltSearchJsonObject(null)).toBe(false);
    expect(isBoltSearchJsonObject([1])).toBe(false);
  });

  it("textQueryFromBoltSearchBody prefers textQuery over q and truncates", () => {
    expect(textQueryFromBoltSearchBody({ textQuery: "  hi  " })).toBe("hi");
    expect(textQueryFromBoltSearchBody({ q: "fallback" })).toBe("fallback");
    expect(textQueryFromBoltSearchBody({ textQuery: "first", q: "second" })).toBe("first");
    const long = "x".repeat(300);
    expect(textQueryFromBoltSearchBody({ textQuery: long }).length).toBe(200);
  });

  it("limitFromBoltSearchBody clamps and defaults", () => {
    expect(limitFromBoltSearchBody({})).toBe(15);
    expect(limitFromBoltSearchBody({ limit: 3 })).toBe(3);
    expect(limitFromBoltSearchBody({ limit: 999 })).toBe(50);
    expect(limitFromBoltSearchBody({ limit: NaN })).toBe(15);
  });
});

describe("full graph body helpers", () => {
  it("isBoltFullGraphJsonObject matches plain objects", () => {
    expect(isBoltFullGraphJsonObject({ dataset: "small" })).toBe(true);
    expect(isBoltFullGraphJsonObject(null)).toBe(false);
    expect(isBoltFullGraphJsonObject([1])).toBe(false);
  });

  it("fullGraphCapsFromBody defaults and clamps", () => {
    expect(fullGraphCapsFromBody({})).toBe(2000);
    expect(fullGraphCapsFromBody({ limitPerLabel: 100 })).toBe(100);
    expect(fullGraphCapsFromBody({ limit: 50 })).toBe(50);
    expect(fullGraphCapsFromBody({ limitPerLabel: 999_999 })).toBe(10000);
    expect(fullGraphCapsFromBody({ limitPerLabel: NaN })).toBe(2000);
    expect(fullGraphCapsFromBody({ limit: 10, limitPerLabel: 25 })).toBe(25);
  });
});

describe("closeNeo4jDriverSafely", () => {
  it("awaits driver.close when it resolves", async () => {
    const close = vi.fn().mockResolvedValue(undefined);
    await closeNeo4jDriverSafely({ close });
    expect(close).toHaveBeenCalledTimes(1);
  });

  it("swallows rejection from driver.close", async () => {
    const close = vi.fn().mockRejectedValue(new Error("x"));
    await expect(closeNeo4jDriverSafely({ close })).resolves.toBeUndefined();
  });
});
