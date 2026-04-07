import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fetchMock = vi.fn();

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "");
  fetchMock.mockReset();
  globalThis.fetch = fetchMock;
});

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("Home page", () => {
  it("renders GraphRagExplorer", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      if (u.includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 1,
            dataset_default: "small",
            ollama: {
              configured: false,
              base_url: "",
              model: "tinyllama",
              reachable: false,
              model_available: null,
              detail: "OLLAMA_BASE_URL not set",
            },
            whisper: {
              configured: false,
              base_url: "",
              health_path: "/health",
              reachable: false,
              http_status: null,
              detail: "WHISPER_BASE_URL not set",
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });

    const Home = (await import("./page")).default;
    render(<Home />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /MKGRAG explorer/i })).toBeInTheDocument();
    });
  });
});
