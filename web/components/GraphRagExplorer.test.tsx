import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GraphRagExplorer } from "./GraphRagExplorer";

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

const fetchMock = vi.fn();

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "");
  fetchMock.mockReset();
  globalThis.fetch = fetchMock;
});

afterEach(() => {
  vi.unstubAllEnvs();
});

function healthJson() {
  return {
    ok: true,
    json: async () => ({
      backend: "memory",
      chunk_count: 3,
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
  };
}

describe("GraphRagExplorer", () => {
  it("loads health and shows service dashboard", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve(healthJson());
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(/Ollama \(LLM\)/)).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(/Whisper \(ASR\)/)).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(/memory/)).toBeInTheDocument());
  });

  it("health shows Ollama configured without pulled/missing hint when model_available is null", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 1,
            dataset_default: "small",
            ollama: {
              configured: true,
              base_url: "http://ollama:11434",
              model: "m",
              reachable: true,
              model_available: null,
              detail: null,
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
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/http:\/\/ollama:11434/)).toBeInTheDocument());
    expect(screen.queryByText(/missing in \/api\/tags/)).not.toBeInTheDocument();
    expect(screen.queryByText(/\(pulled\)/)).not.toBeInTheDocument();
  });

  it("health shows em dash when Ollama configured but base_url empty", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 0,
            dataset_default: "small",
            ollama: {
              configured: true,
              base_url: "",
              model: "m",
              reachable: true,
              model_available: true,
              detail: null,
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
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText("—")).toBeInTheDocument());
  });

  it("health dashboard shows Ollama degraded when model is missing from tags", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 1,
            dataset_default: "small",
            ollama: {
              configured: true,
              base_url: "http://ollama:11434",
              model: "wanted",
              reachable: true,
              model_available: false,
              detail: "Ollama is up but model 'wanted' was not found in /api/tags",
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
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText("Degraded")).toBeInTheDocument());
    expect(screen.getByText(/missing in \/api\/tags/)).toBeInTheDocument();
    expect(screen.getByText(/was not found in \/api\/tags/)).toBeInTheDocument();
  });

  it("health dashboard shows Ollama unreachable when server errors", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 1,
            dataset_default: "small",
            ollama: {
              configured: true,
              base_url: "http://ollama:11434",
              model: "tinyllama",
              reachable: false,
              model_available: null,
              detail: "Connection refused",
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
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText("Unreachable")).toBeInTheDocument());
    expect(screen.getByText("Connection refused")).toBeInTheDocument();
  });

  it("health dashboard shows Ollama OK with pulled model and Whisper OK with HTTP status", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            backend: "memory",
            chunk_count: 2,
            dataset_default: "small",
            ollama: {
              configured: true,
              base_url: "http://ollama:11434",
              model: "llama3",
              reachable: true,
              model_available: true,
              detail: null,
            },
            whisper: {
              configured: true,
              base_url: "http://whisper:9000",
              health_path: "/health",
              reachable: true,
              http_status: 200,
              detail: null,
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getAllByText("OK").length).toBeGreaterThanOrEqual(3));
    expect(screen.getByText(/\(pulled\)/)).toBeInTheDocument();
    expect(screen.getByText(/whisper:9000.*\/health/)).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
  });

  it("health dashboard shows Whisper OK without HTTP row when http_status is null", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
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
              configured: true,
              base_url: "http://whisper:9000",
              health_path: "/live",
              reachable: true,
              http_status: null,
              detail: null,
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/whisper:9000\/live/)).toBeInTheDocument());
    expect(screen.queryByText("HTTP")).not.toBeInTheDocument();
  });

  it("health dashboard refresh triggers another health fetch", async () => {
    const user = userEvent.setup();
    let healthCalls = 0;
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
        healthCalls += 1;
        return Promise.resolve(healthJson());
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(healthCalls).toBe(1));
    await user.click(screen.getByRole("button", { name: /Refresh/i }));
    await waitFor(() => expect(healthCalls).toBeGreaterThanOrEqual(2));
  });

  it("health dashboard shows Whisper unreachable on bad HTTP status", async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) {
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
              configured: true,
              base_url: "http://whisper:9000",
              health_path: "/v1/ready",
              reachable: false,
              http_status: 503,
              detail: "HTTP 503",
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText("HTTP 503")).toBeInTheDocument());
    const unreachable = screen.getAllByText("Unreachable");
    expect(unreachable.length).toBeGreaterThanOrEqual(1);
  });

  it("shows unreachable when health fetch throws", async () => {
    fetchMock.mockRejectedValue(new Error("down"));
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/API unreachable/)).toBeInTheDocument());
    expect(screen.getByText(/127\.0\.0\.1:8088/)).toBeInTheDocument();
  });

  it("shows unreachable when health response is not ok", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 503 });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/API unreachable/)).toBeInTheDocument());
  });

  it("prefixes API base from NEXT_PUBLIC_MKGRAG_API_URL", async () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "http://custom:7777/");
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) {
        expect(u).toMatch(/^http:\/\/custom:7777\/graph-rag\/health/);
        return Promise.resolve(healthJson());
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
  });

  it("runs search, shows hits and Neo4j Bolt action", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [
              {
                chunk_id: "chunklonger01",
                score: 0.81234,
                text_snippet: "hit snippet body",
              },
            ],
          }),
        });
      }
      return Promise.reject(new Error(`unexpected fetch ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => expect(screen.getByText("hit snippet body")).toBeInTheDocument());
    expect(screen.getByText(/score 0\.8123/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument();
  });

  it("surfaces search HTTP errors", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: false,
          statusText: "Bad",
          text: async () => "nope body",
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => expect(screen.getByText("nope body")).toBeInTheDocument());
  });

  it("uses statusText when search error body is empty", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: false,
          statusText: "Unprocessable",
          text: async () => "",
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => expect(screen.getByText("Unprocessable")).toBeInTheDocument());
  });

  it("surfaces non-Error rejects from search", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) return Promise.reject("plain");
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => expect(screen.getByText("plain")).toBeInTheDocument());
  });

  it("shows LLM answer when include_llm returns answer", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            answer: "synthesized",
            hits: [{ chunk_id: "AAAAAAAAA", score: 1, text_snippet: "x" }],
          }),
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("checkbox", { name: /Include LLM answer/i }));
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => expect(screen.getByText("synthesized")).toBeInTheDocument());
  });

  it("loads Bolt neighborhood, shows loading, then subgraph", async () => {
    const user = userEvent.setup();
    let boltStarted = false;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "chunkbolt01", score: 0.3, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        const body = JSON.parse(String(init?.body ?? "{}")) as { chunkId?: string; dataset?: string };
        expect(body).toEqual(expect.objectContaining({ chunkId: "chunkbolt01", dataset: "small" }));
        boltStarted = true;
        return new Promise((resolve) => {
          setTimeout(() => {
            resolve({
              ok: true,
              json: async () => ({
                subgraph: {
                  nodes: [{ id: "n1", label: "N", group: "chunk" }],
                  edges: [],
                },
              }),
            });
          }, 20);
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(boltStarted).toBe(true));
    await waitFor(() => expect(screen.getByText(/Neighborhood \(Bolt \/ Neo4j driver\)/)).toBeInTheDocument());
    await waitFor(() => expect(document.querySelectorAll(".react-flow").length).toBeGreaterThan(0));
  });

  it("shows Bolt error from API detail", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "chunkerr01", score: 0.3, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        return Promise.resolve({
          ok: false,
          statusText: "Bad Gateway",
          json: async () => ({ detail: "bolt detail" }),
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(screen.getByText("bolt detail")).toBeInTheDocument());
  });

  it("uses error field when detail missing on Bolt failure", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "chunkerr02", score: 0.3, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        return Promise.resolve({
          ok: false,
          statusText: "Bad Gateway",
          json: async () => ({ error: "only error" }),
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(screen.getByText("only error")).toBeInTheDocument());
  });

  it("uses statusText when Bolt JSON has no detail or error", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "chunkerr03", score: 0.3, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        return Promise.resolve({
          ok: false,
          statusText: "Teapot",
          json: async () => ({}),
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(screen.getByText("Teapot")).toBeInTheDocument());
  });

  it("surfaces non-Error Bolt rejects", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "chunkerr04", score: 0.3, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) return Promise.reject(404);
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(screen.getByText("404")).toBeInTheDocument());
  });

  it("Bolt neighborhood success without subgraph body does not render flow", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "nobolt01", score: 0.2, text_snippet: "s" }],
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({}),
        });
      }
      return Promise.reject(new Error(`unexpected ${u}`));
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i })).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: /Load Neo4j neighborhood \(Bolt\)/i }));
    await waitFor(() => expect(screen.queryByText(/Loading/)).not.toBeInTheDocument());
    expect(document.querySelectorAll(".react-flow").length).toBe(0);
  });

  it("falls back to default API URL when NEXT_PUBLIC_MKGRAG_API_URL is empty", async () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "");
    fetchMock.mockResolvedValue({ ok: false, status: 503 });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/127\.0\.0\.1:8088/)).toBeInTheDocument());
  });

  it("strips trailing slash from NEXT_PUBLIC_MKGRAG_API_URL", async () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "http://host:9/");
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) {
        expect(u.startsWith("http://host:9/graph-rag/health")).toBe(true);
        return Promise.resolve(healthJson());
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
  });

  it("treats API URL of only slash as unset for fetch base", async () => {
    vi.stubEnv("NEXT_PUBLIC_MKGRAG_API_URL", "/");
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) {
        expect(u.startsWith("http://127.0.0.1:8088/graph-rag/health")).toBe(true);
        return Promise.resolve(healthJson());
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
  });

  it("sends embedding_mode and shows notice when server built new vectors", async () => {
    const user = userEvent.setup();
    let posted: unknown;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/graph-rag/search")) {
        posted = JSON.parse(String(init?.body ?? "{}"));
        return Promise.resolve({
          ok: true,
          json: async () => ({
            hits: [{ chunk_id: "cccccccccc", score: 1, text_snippet: "x" }],
            embedding_mode: "metadata",
            chunks_embedded: 2,
            embedding_prepare_seconds: 0.5,
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );
    await user.selectOptions(screen.getByLabelText(/Embedding source/i), "metadata");
    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    await waitFor(() => {
      expect((posted as { embedding_mode?: string }).embedding_mode).toBe("metadata");
      expect(screen.getByText(/Computed 2 new/)).toBeInTheDocument();
    });
  });

  it("updates controlled fields", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Graph RAG API/ })).toBeInTheDocument(),
    );

    const queryInput = screen.getByLabelText(/^Query$/i);
    await user.clear(queryInput);
    await user.type(queryInput, "new q");
    expect(queryInput).toHaveValue("new q");

    await user.selectOptions(screen.getByLabelText(/^Dataset$/i), "medium");
    expect(screen.getByLabelText(/^Dataset$/i)).toHaveValue("medium");

    const topK = screen.getByLabelText(/^Top K$/i);
    await user.clear(topK);
    await user.type(topK, "3");
    expect(topK).toHaveValue(3);

    await user.click(screen.getByRole("checkbox", { name: /Include LLM answer/i }));

    await user.selectOptions(screen.getByLabelText(/Embedding source/i), "full");
    expect(screen.getByLabelText(/Embedding source/i)).toHaveValue("full");
  });

  it("knowledge graph search POSTs bolt-search and shows merged matches", async () => {
    const user = userEvent.setup();
    let boltBody: unknown;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/api/graph/bolt-search")) {
        boltBody = JSON.parse(String(init?.body ?? "{}"));
        return Promise.resolve({
          ok: true,
          json: async () => ({
            matchCount: 2,
            chunks: [
              { chunk_id: "aaaaaaaaaaaaaaaa", text_excerpt: "excerpt one" },
              { chunk_id: "bbbbbbbbbbbbbbbb", text_excerpt: "excerpt two" },
            ],
            subgraph: {
              nodes: [{ id: "TranscriptChunk:aaaaaaaaaaaaaaaa", label: "0.0s–1.0s", group: "chunk" }],
              edges: [],
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search \(Neo4j Bolt\)/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "hero");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => {
      expect((boltBody as { textQuery?: string }).textQuery).toBe("hero");
      expect((boltBody as { limit?: number }).limit).toBe(20);
      expect(screen.getByTestId("bolt-graph-search-summary")).toHaveTextContent("2");
      expect(screen.getByTestId("bolt-graph-search-summary")).toHaveTextContent("chunks matched in Bolt");
      expect(screen.getByText(/excerpt one/)).toBeInTheDocument();
    });
  });

  it("knowledge graph search uses statusText when error JSON has no fields", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-search")) {
        return Promise.resolve({
          ok: false,
          status: 502,
          statusText: "Bad Gateway",
          json: async () => ({}),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "ab");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => expect(screen.getByText("Bad Gateway")).toBeInTheDocument());
  });

  it("knowledge graph search coerces non-numeric matchCount and missing chunks", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            matchCount: "nope",
            chunks: null,
            subgraph: { nodes: [{ id: "n", label: "L", group: "chunk" }], edges: [] },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "qq");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => {
      expect(screen.getByTestId("bolt-graph-search-summary")).toHaveTextContent("0");
    });
  });

  it("knowledge graph search uses error field when detail missing", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/api/graph/bolt-search")) {
        return Promise.resolve({
          ok: false,
          status: 400,
          statusText: "Bad Request",
          json: async () => ({ error: "bad query" }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "ab");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => expect(screen.getByText("bad query")).toBeInTheDocument());
  });

  it("knowledge graph search uses singular summary for one match", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            matchCount: 1,
            chunks: [{ chunk_id: "onechunkid00001", text_excerpt: "only" }],
            subgraph: {
              nodes: [{ id: "TranscriptChunk:onechunkid00001", label: "0s", group: "chunk" }],
              edges: [],
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "on");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() =>
      expect(screen.getByTestId("bolt-graph-search-summary")).toHaveTextContent("chunk matched in Bolt"),
    );
  });

  it("knowledge graph hit can trigger Bolt neighborhood load", async () => {
    const user = userEvent.setup();
    let boltNeighborhoodBody: unknown;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/api/graph/bolt-search")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            matchCount: 1,
            chunks: [{ chunk_id: "kgchunk000000001", text_excerpt: "x" }],
            subgraph: {
              nodes: [{ id: "TranscriptChunk:kgchunk000000001", label: "0s", group: "chunk" }],
              edges: [],
            },
          }),
        });
      }
      if (u.includes("/api/graph/bolt-neighborhood")) {
        boltNeighborhoodBody = JSON.parse(String(init?.body ?? "{}"));
        return Promise.resolve({
          ok: true,
          json: async () => ({
            subgraph: {
              nodes: [
                { id: "TranscriptChunk:kgchunk000000001", label: "0s", group: "chunk" },
                { id: "Video:vkg", label: "V", group: "video" },
              ],
              edges: [{ from: "Video:vkg", to: "TranscriptChunk:kgchunk000000001", label: "HAS_CHUNK" }],
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "xx");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => expect(screen.getByText(/Focus neighborhood \(Bolt\)/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /Focus neighborhood \(Bolt\)/ }));
    await waitFor(() => {
      expect((boltNeighborhoodBody as { chunkId?: string }).chunkId).toBe("kgchunk000000001");
      expect(screen.getByText(/Neighborhood \(Bolt \/ Neo4j driver\)/)).toBeInTheDocument();
    });
  });

  it("knowledge graph search shows API error detail from JSON body", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const u = urlOf(input);
      if (u.includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (u.includes("/api/graph/bolt-search")) {
        expect(JSON.parse(String(init?.body ?? "{}")).textQuery).toBe("ab");
        return Promise.resolve({
          ok: false,
          status: 502,
          statusText: "Bad",
          json: async () => ({ detail: "Cypher not supported here" }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "ab");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => expect(screen.getByText(/Cypher not supported here/)).toBeInTheDocument());
  });

  it("knowledge graph search stringifies non-Error failures", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-search")) {
        return Promise.reject("offline");
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "xy");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    await waitFor(() => expect(screen.getByText("offline")).toBeInTheDocument());
  });

  it("knowledge graph search shows validation when query is too short", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Knowledge graph search/i })).toBeInTheDocument(),
    );
    await user.type(screen.getByPlaceholderText(/Substring in stored chunk text/i), "a");
    await user.click(screen.getByRole("button", { name: /Search knowledge graph/i }));
    expect(screen.getByText(/at least 2 characters/i)).toBeInTheDocument();
    const boltCalls = fetchMock.mock.calls.filter((c) => urlOf(c[0] as RequestInfo).includes("/api/graph/bolt-search"));
    expect(boltCalls.length).toBe(0);
  });

  it("Knowledge graph tab loads full graph from Neo4j", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            subgraph: {
              nodes: [{ id: "Video:v1", label: "V", group: "video" }],
              edges: [],
            },
            stats: {
              videos: 1,
              chunks: 0,
              entities: 0,
              channels: 0,
              nodes: 1,
              edges: 0,
            },
            truncated: false,
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() => {
      const section = screen.getByRole("heading", { name: /Full knowledge graph \(Neo4j\)/ }).closest("section");
      expect(section?.textContent).toMatch(/1\s+nodes/);
    });
    const fullGraphCalls = fetchMock.mock.calls.filter((c) =>
      urlOf(c[0] as RequestInfo).includes("/api/graph/bolt-full-graph"),
    );
    expect(fullGraphCalls).toHaveLength(1);
    const init = fullGraphCalls[0][1] as RequestInit;
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toMatchObject({
      dataset: "small",
      limitPerLabel: 2000,
    });
  });

  it("Knowledge graph tab shows message when subgraph has no nodes", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            subgraph: { nodes: [], edges: [] },
            stats: { videos: 0, chunks: 0, entities: 0, channels: 0, nodes: 0, edges: 0 },
            truncated: false,
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() =>
      expect(screen.getByText(/No nodes returned for this dataset/)).toBeInTheDocument(),
    );
  });

  it("Knowledge graph tab surfaces Bolt error detail", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: false,
          status: 503,
          json: async () => ({ error: "Bolt not configured", detail: "Set NEO4J_URI" }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() => expect(screen.getByText("Set NEO4J_URI")).toBeInTheDocument());
  });

  it("Knowledge graph tab uses statusText when error JSON omits detail and error", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: false,
          status: 502,
          statusText: "Bad Gateway",
          json: async () => ({}),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() => expect(screen.getByText("Bad Gateway")).toBeInTheDocument());
  });

  it("Knowledge graph tab stringifies non-Error fetch failures", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.reject("graph offline");
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() => expect(screen.getByText("graph offline")).toBeInTheDocument());
  });

  it("Knowledge graph tab updates per-label limit control", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    const limitInput = screen.getByRole("spinbutton", { name: /Max nodes per label/i });
    await user.clear(limitInput);
    await user.type(limitInput, "500");
    expect(limitInput).toHaveValue(500);
  });

  it("switches between Search and Knowledge graph tabs", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    expect(screen.getByRole("heading", { name: /Full knowledge graph \(Neo4j\)/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Search & explore/ }));
    expect(screen.getByRole("heading", { name: /^Search$/ })).toBeInTheDocument();
  });

  it("Knowledge graph tab loads subgraph without stats or truncated fields", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            subgraph: {
              nodes: [{ id: "Video:v1", label: "V", group: "video" }],
              edges: [],
            },
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() => {
      const section = screen.getByRole("heading", { name: /Full knowledge graph \(Neo4j\)/ }).closest("section");
      expect(section?.textContent).toMatch(/Load full graph/);
    });
  });

  it("changes dataset from the Knowledge graph tab", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    const datasetSelect = screen.getByLabelText(/^Dataset$/i);
    await user.selectOptions(datasetSelect, "medium");
    expect(datasetSelect).toHaveValue("medium");
  });

  it("Knowledge graph tab shows truncated notice", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (urlOf(input).includes("/graph-rag/health")) return Promise.resolve(healthJson());
      if (urlOf(input).includes("/api/graph/bolt-full-graph")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            subgraph: {
              nodes: [{ id: "Video:v1", label: "V", group: "video" }],
              edges: [],
            },
            stats: { videos: 1, chunks: 0, entities: 0, channels: 0, nodes: 1, edges: 0 },
            truncated: true,
          }),
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    render(<GraphRagExplorer />);
    await waitFor(() => expect(screen.getByText(/Service health/)).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /^Knowledge graph$/ }));
    await user.click(screen.getByRole("button", { name: /Load full graph from Neo4j/i }));
    await waitFor(() =>
      expect(screen.getByText(/Truncated or incomplete/)).toBeInTheDocument(),
    );
  });
});
