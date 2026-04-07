import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mkgragApiBaseUrl } from "./api-base";

describe("mkgragApiBaseUrl", () => {
  beforeEach(() => {
    vi.unstubAllEnvs();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("returns default when env is unset", () => {
    expect(mkgragApiBaseUrl()).toBe("http://127.0.0.1:8088");
  });

  it("returns default when env is empty string", () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "");
    expect(mkgragApiBaseUrl()).toBe("http://127.0.0.1:8088");
  });

  it("returns default when env is only slash", () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "/");
    expect(mkgragApiBaseUrl()).toBe("http://127.0.0.1:8088");
  });

  it("strips one trailing slash from a full URL", () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "http://example:8080/");
    expect(mkgragApiBaseUrl()).toBe("http://example:8080");
  });

  it("leaves URL unchanged when there is no trailing slash", () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "http://example:8080");
    expect(mkgragApiBaseUrl()).toBe("http://example:8080");
  });

  it("preserves non-empty odd values that are not slash-only", () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "\t");
    expect(mkgragApiBaseUrl()).toBe("\t");
  });
});
