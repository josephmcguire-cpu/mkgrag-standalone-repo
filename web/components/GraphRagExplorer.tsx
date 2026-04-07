"use client";

import { useCallback, useEffect, useState } from "react";
import type {
  DatasetName,
  EmbeddingMode,
  GraphRagHealth,
  GraphRagSearchRequest,
  GraphRagSearchResponse,
  GraphSubgraph,
  OllamaServiceHealth,
  WhisperServiceHealth,
} from "@/lib/mkgrag-types";
import { mkgragApiBaseUrl } from "@/lib/api-base";
import { subgraphToFlow } from "@/lib/subgraph-to-flow";
import { RawFlowGraph } from "@/components/SubgraphFlow";

type MainTab = "explore" | "knowledge-graph";

type BoltRouteErrorJson = { detail?: string; error?: string; hints?: string[] };

function formatBoltRouteError(data: BoltRouteErrorJson, statusText: string): string {
  const main = data.detail || data.error || statusText;
  const hints = Array.isArray(data.hints)
    ? data.hints.filter((h) => typeof h === "string" && h.trim())
    : [];
  if (hints.length === 0) {
    return main;
  }
  return `${main}\n\n${hints.map((h) => `• ${h}`).join("\n")}`;
}

export function GraphRagExplorer() {
  const [mainTab, setMainTab] = useState<MainTab>("explore");
  const [query, setQuery] = useState("superhero trailer");
  const [dataset, setDataset] = useState<DatasetName>("small");
  const [topK, setTopK] = useState(8);
  const [includeLlm, setIncludeLlm] = useState(false);
  const [embeddingMode, setEmbeddingMode] = useState<EmbeddingMode>("transcript");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GraphRagSearchResponse | null>(null);
  const [health, setHealth] = useState<GraphRagHealth | null>(null);
  const [healthLoading, setHealthLoading] = useState(false);
  const [boltSub, setBoltSub] = useState<GraphSubgraph | null>(null);
  const [boltError, setBoltError] = useState<string | null>(null);
  const [boltLoading, setBoltLoading] = useState(false);
  const [kgQuery, setKgQuery] = useState("");
  const [kgSub, setKgSub] = useState<GraphSubgraph | null>(null);
  const [kgChunks, setKgChunks] = useState<{ chunk_id: string; text_excerpt: string }[]>([]);
  const [kgMatchCount, setKgMatchCount] = useState<number | null>(null);
  const [kgLoading, setKgLoading] = useState(false);
  const [kgError, setKgError] = useState<string | null>(null);
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>(null);
  const [fullGraphSub, setFullGraphSub] = useState<GraphSubgraph | null>(null);
  const [fullGraphLoading, setFullGraphLoading] = useState(false);
  const [fullGraphError, setFullGraphError] = useState<string | null>(null);
  const [fullGraphStats, setFullGraphStats] = useState<{
    videos: number;
    chunks: number;
    entities: number;
    channels: number;
    nodes: number;
    edges: number;
  } | null>(null);
  const [fullGraphTruncated, setFullGraphTruncated] = useState<boolean | null>(null);
  const [fullGraphLimit, setFullGraphLimit] = useState(2000);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const r = await fetch(`${mkgragApiBaseUrl()}/graph-rag/health`);
      if (r.ok) {
        setHealth((await r.json()) as GraphRagHealth);
      } else {
        setHealth(null);
      }
    } catch {
      setHealth(null);
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  const runSearch = async () => {
    setError(null);
    setLoading(true);
    setResult(null);
    setBoltSub(null);
    setKgSub(null);
    setKgChunks([]);
    setKgMatchCount(null);
    setKgError(null);
    setSelectedChunkId(null);
    const body: GraphRagSearchRequest = {
      query,
      top_k: topK,
      dataset,
      include_llm_answer: includeLlm,
      embedding_mode: embeddingMode,
    };
    try {
      const r = await fetch(`${mkgragApiBaseUrl()}/graph-rag/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!r.ok) {
        const t = await r.text();
        throw new Error(t || r.statusText);
      }
      const data = (await r.json()) as GraphRagSearchResponse;
      setResult(data);
      const first = data.hits[0]?.chunk_id;
      if (first) {
        setSelectedChunkId(first);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const runBoltGraphSearch = async () => {
    const q = kgQuery.trim();
    if (q.length < 2) {
      setKgError("Enter at least 2 characters to search transcript text in the graph.");
      return;
    }
    setKgError(null);
    setKgLoading(true);
    setKgSub(null);
    setKgChunks([]);
    setKgMatchCount(null);
    try {
      const r = await fetch("/api/graph/bolt-search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ textQuery: q, dataset, limit: 20 }),
      });
      const data = (await r.json()) as {
        subgraph?: GraphSubgraph;
        chunks?: { chunk_id: string; text_excerpt: string }[];
        matchCount?: number;
        error?: string;
        detail?: string;
        hints?: string[];
      };
      if (!r.ok) {
        throw new Error(formatBoltRouteError(data, r.statusText));
      }
      setKgMatchCount(typeof data.matchCount === "number" ? data.matchCount : 0);
      setKgChunks(Array.isArray(data.chunks) ? data.chunks : []);
      if (data.subgraph?.nodes?.length) {
        setKgSub(data.subgraph);
      }
    } catch (e) {
      setKgError(e instanceof Error ? e.message : String(e));
    } finally {
      setKgLoading(false);
    }
  };

  const loadFullKnowledgeGraph = async () => {
    setFullGraphError(null);
    setFullGraphLoading(true);
    setFullGraphSub(null);
    setFullGraphStats(null);
    setFullGraphTruncated(null);
    try {
      const r = await fetch("/api/graph/bolt-full-graph", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset,
          limitPerLabel: fullGraphLimit,
        }),
      });
      const data = (await r.json()) as {
        subgraph?: GraphSubgraph;
        stats?: {
          videos: number;
          chunks: number;
          entities: number;
          channels: number;
          nodes: number;
          edges: number;
        };
        truncated?: boolean;
        error?: string;
        detail?: string;
        hints?: string[];
      };
      if (!r.ok) {
        throw new Error(formatBoltRouteError(data, r.statusText));
      }
      if (data.stats) {
        setFullGraphStats(data.stats);
      }
      if (typeof data.truncated === "boolean") {
        setFullGraphTruncated(data.truncated);
      }
      if (data.subgraph?.nodes?.length) {
        setFullGraphSub(data.subgraph);
      } else {
        setFullGraphError("No nodes returned for this dataset (is Neo4j seeded for it?).");
      }
    } catch (e) {
      setFullGraphError(e instanceof Error ? e.message : String(e));
    } finally {
      setFullGraphLoading(false);
    }
  };

  const loadBoltNeighborhood = async (chunkId: string) => {
    setBoltError(null);
    setBoltLoading(true);
    setBoltSub(null);
    setSelectedChunkId(chunkId);
    try {
      const r = await fetch("/api/graph/bolt-neighborhood", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chunkId, dataset }),
      });
      const data = (await r.json()) as {
        subgraph?: GraphSubgraph;
        error?: string;
        detail?: string;
        hints?: string[];
      };
      if (!r.ok) {
        throw new Error(formatBoltRouteError(data, r.statusText));
      }
      if (data.subgraph) {
        setBoltSub(data.subgraph);
      }
    } catch (e) {
      setBoltError(e instanceof Error ? e.message : String(e));
    } finally {
      setBoltLoading(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-10">
      <header className="border-b border-zinc-200 pb-6 dark:border-zinc-700">
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
          MKGRAG explorer
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-zinc-600 dark:text-zinc-400">
          Vector search via FastAPI; explore the knowledge graph with the same Bolt protocol as{" "}
          <span className="font-medium text-zinc-700 dark:text-zinc-300">Neo4j Browser</span> (Neo4j
          JavaScript driver against Neo4j, server-side only).
        </p>
        {health ? (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Service health</p>
              <button
                type="button"
                className="rounded-md border border-zinc-300 px-2 py-1 text-xs text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-600 dark:text-zinc-200 dark:hover:bg-zinc-800"
                disabled={healthLoading}
                onClick={() => void loadHealth()}
              >
                {healthLoading ? "Refreshing…" : "Refresh"}
              </button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <ServiceHealthTile title="Graph RAG API" tone="ok">
                <p>
                  backend <span className="font-mono">{health.backend}</span>
                </p>
                <p>
                  chunks <span className="font-mono">{health.chunk_count}</span>
                </p>
                <p>
                  default dataset <span className="font-mono">{health.dataset_default}</span>
                </p>
              </ServiceHealthTile>
              <ServiceHealthTile title="Ollama (LLM)" tone={ollamaTone(health.ollama)}>
                {health.ollama.configured ? (
                  <>
                    <p>
                      <span className="font-mono">{health.ollama.base_url || "—"}</span>
                    </p>
                    <p>
                      model <span className="font-mono">{health.ollama.model}</span>
                      {health.ollama.model_available === true
                        ? " (pulled)"
                        : health.ollama.model_available === false
                          ? " (missing in /api/tags)"
                          : null}
                    </p>
                  </>
                ) : (
                  <p>Set OLLAMA_BASE_URL for optional search blurbs.</p>
                )}
                {health.ollama.detail ? (
                  <p className="text-zinc-500 dark:text-zinc-400">{health.ollama.detail}</p>
                ) : null}
              </ServiceHealthTile>
              <ServiceHealthTile title="Whisper (ASR)" tone={whisperTone(health.whisper)}>
                {health.whisper.configured ? (
                  <>
                    <p>
                      GET{" "}
                      <span className="font-mono">
                        {health.whisper.base_url}
                        {health.whisper.health_path}
                      </span>
                    </p>
                    {health.whisper.http_status != null ? (
                      <p>
                        HTTP <span className="font-mono">{health.whisper.http_status}</span>
                      </p>
                    ) : null}
                  </>
                ) : (
                  <p>Set WHISPER_BASE_URL (+ WHISPER_HEALTH_PATH) for ingest ASR checks.</p>
                )}
                {health.whisper.detail ? (
                  <p className="text-zinc-500 dark:text-zinc-400">{health.whisper.detail}</p>
                ) : null}
              </ServiceHealthTile>
            </div>
          </div>
        ) : (
          <p className="mt-3 text-xs text-amber-700 dark:text-amber-400">
            API unreachable at {mkgragApiBaseUrl()} — start the Python service or set NEXT_PUBLIC_MKGRAG_API_URL.
          </p>
        )}
      </header>

      <nav
        className="flex flex-wrap gap-2 border-b border-zinc-200 pb-3 dark:border-zinc-700"
        aria-label="Primary"
      >
        <button
          type="button"
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${
            mainTab === "explore"
              ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
              : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
          }`}
          onClick={() => setMainTab("explore")}
        >
          Search & explore
        </button>
        <button
          type="button"
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${
            mainTab === "knowledge-graph"
              ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
              : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
          }`}
          onClick={() => setMainTab("knowledge-graph")}
        >
          Knowledge graph
        </button>
      </nav>

      {mainTab === "knowledge-graph" ? (
        <section className="flex flex-col gap-4 rounded-xl border border-emerald-200/80 bg-emerald-50/30 p-6 shadow-sm dark:border-emerald-900/40 dark:bg-emerald-950/20">
          <div>
            <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-100">Full knowledge graph (Neo4j)</h2>
            <p className="mt-1 text-xs text-zinc-600 dark:text-zinc-400">
              Loads all <span className="font-mono">Video</span>, <span className="font-mono">TranscriptChunk</span>,{" "}
              referenced <span className="font-mono">Entity</span>, and <span className="font-mono">Channel</span> nodes
              for the selected dataset via <code className="rounded bg-white/80 px-1 dark:bg-zinc-900">NEO4J_URI</code>.
              Large graphs are capped per label (default 2000); increase carefully.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-zinc-600 dark:text-zinc-400">Dataset</span>
              <select
                className="rounded-md border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-600 dark:bg-zinc-900"
                value={dataset}
                onChange={(e) => setDataset(e.target.value as DatasetName)}
              >
                <option value="small">small</option>
                <option value="medium">medium</option>
                <option value="large">large</option>
                <option value="catalog">catalog</option>
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-zinc-600 dark:text-zinc-400">Max nodes per label (videos, chunks, …)</span>
              <input
                type="number"
                min={1}
                max={10000}
                className="rounded-md border border-zinc-300 px-3 py-2 dark:border-zinc-600 dark:bg-zinc-900"
                value={fullGraphLimit}
                onChange={(e) => setFullGraphLimit(Number(e.target.value))}
              />
            </label>
          </div>
          <button
            type="button"
            className="w-fit rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            disabled={fullGraphLoading}
            onClick={() => void loadFullKnowledgeGraph()}
          >
            {fullGraphLoading ? "Loading graph…" : "Load full graph from Neo4j"}
          </button>
          {fullGraphError ? <p className="text-sm text-red-600 dark:text-red-400">{fullGraphError}</p> : null}
          {fullGraphStats ? (
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              <span className="font-mono">{fullGraphStats.nodes}</span> nodes,{" "}
              <span className="font-mono">{fullGraphStats.edges}</span> edges ({fullGraphStats.videos} videos,{" "}
              {fullGraphStats.chunks} chunks, {fullGraphStats.entities} entities, {fullGraphStats.channels} channels).
              {fullGraphTruncated ? (
                <span className="text-amber-800 dark:text-amber-200"> Truncated or incomplete (limit or missing entities).</span>
              ) : null}
            </p>
          ) : null}
          {fullGraphSub?.nodes?.length ? (
            <BoltFlow
              subgraph={fullGraphSub}
              chunkKey={`full:${dataset}:${fullGraphSub.nodes.length}`}
              heightClassName="min-h-[520px] h-[min(72vh,920px)]"
            />
          ) : null}
        </section>
      ) : (
        <>
      <section className="flex flex-col gap-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-700 dark:bg-zinc-950">
        <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-100">Search</h2>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-zinc-600 dark:text-zinc-400">Query</span>
          <input
            className="rounded-md border border-zinc-300 bg-white px-3 py-2 text-zinc-900 dark:border-zinc-600 dark:bg-zinc-900 dark:text-zinc-100"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-zinc-600 dark:text-zinc-400">Dataset</span>
            <select
              className="rounded-md border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-600 dark:bg-zinc-900"
              value={dataset}
              onChange={(e) => setDataset(e.target.value as DatasetName)}
            >
              <option value="small">small</option>
              <option value="medium">medium</option>
              <option value="large">large</option>
              <option value="catalog">catalog</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-zinc-600 dark:text-zinc-400">Top K</span>
            <input
              type="number"
              min={1}
              max={64}
              className="rounded-md border border-zinc-300 px-3 py-2 dark:border-zinc-600 dark:bg-zinc-900"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
            />
          </label>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={includeLlm} onChange={(e) => setIncludeLlm(e.target.checked)} />
          Include LLM answer (requires Ollama)
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-zinc-600 dark:text-zinc-400">Embedding source (retrieval space)</span>
          <select
            className="rounded-md border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-600 dark:bg-zinc-900"
            value={embeddingMode}
            onChange={(e) => setEmbeddingMode(e.target.value as EmbeddingMode)}
          >
            <option value="transcript">Transcript only</option>
            <option value="metadata">Metadata (title, description, channel, URL)</option>
            <option value="full">Full (metadata + transcript)</option>
          </select>
          <span className="text-xs text-zinc-500">
            Vectors are stored per mode; switching modes may trigger server-side embedding (wait on search).
          </span>
        </label>
        <button
          type="button"
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
          disabled={loading}
          onClick={() => void runSearch()}
        >
          {loading ? "Searching…" : "Search"}
        </button>
        {error ? <p className="text-sm text-red-600 dark:text-red-400">{error}</p> : null}
        {result &&
        result.chunks_embedded != null &&
        result.chunks_embedded > 0 &&
        result.embedding_prepare_seconds != null ? (
          <p className="text-xs text-amber-800 dark:text-amber-200">
            Computed {result.chunks_embedded} new &quot;{result.embedding_mode}&quot; embedding(s) in{" "}
            {result.embedding_prepare_seconds.toFixed(2)}s — later searches reuse them.
          </p>
        ) : null}
      </section>

      <section className="flex flex-col gap-4 rounded-xl border border-indigo-200/80 bg-indigo-50/40 p-6 shadow-sm dark:border-indigo-900/50 dark:bg-indigo-950/20">
        <div>
          <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-100">
            Knowledge graph search (Neo4j Bolt)
          </h2>
          <p className="mt-1 text-xs text-zinc-600 dark:text-zinc-400">
            Runs parameterized Cypher on <code className="rounded bg-white/80 px-1 dark:bg-zinc-900">TranscriptChunk.text</code>{" "}
            CONTAINS (same DB as Neo4j Browser at{" "}
            <code className="rounded bg-white/80 px-1 dark:bg-zinc-900">bolt://127.0.0.1:17687</code> with{" "}
            <code className="rounded bg-white/80 px-1 dark:bg-zinc-900">NEO4J_*</code> credentials). Uses the
            dataset above.
          </p>
        </div>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-zinc-600 dark:text-zinc-400">Graph text contains</span>
          <input
            className="rounded-md border border-zinc-300 bg-white px-3 py-2 text-zinc-900 dark:border-zinc-600 dark:bg-zinc-900 dark:text-zinc-100"
            value={kgQuery}
            onChange={(e) => setKgQuery(e.target.value)}
            placeholder="Substring in stored chunk text (case-sensitive)"
          />
        </label>
        <button
          type="button"
          className="w-fit rounded-lg bg-indigo-700 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
          disabled={kgLoading}
          onClick={() => void runBoltGraphSearch()}
        >
          {kgLoading ? "Searching graph…" : "Search knowledge graph"}
        </button>
        {kgError ? <p className="text-sm text-red-600 dark:text-red-400">{kgError}</p> : null}
        {kgMatchCount !== null ? (
          <p className="text-sm text-zinc-700 dark:text-zinc-300" data-testid="bolt-graph-search-summary">
            <span className="font-mono">{kgMatchCount}</span>
            {kgMatchCount === 1 ? " chunk matched in Bolt" : " chunks matched in Bolt"}
          </p>
        ) : null}
        {kgChunks.length > 0 ? (
          <ul className="flex max-h-48 flex-col gap-2 overflow-y-auto rounded-md border border-zinc-200 bg-white p-2 text-sm dark:border-zinc-700 dark:bg-zinc-950">
            {kgChunks.map((c) => (
              <li key={c.chunk_id} className="flex flex-col gap-1 border-b border-zinc-100 pb-2 last:border-0 dark:border-zinc-800">
                <span className="font-mono text-xs text-zinc-500">{c.chunk_id.slice(0, 16)}…</span>
                <span className="text-zinc-800 dark:text-zinc-200">{c.text_excerpt}</span>
                <button
                  type="button"
                  className="w-fit rounded border border-blue-300 bg-blue-50 px-2 py-0.5 text-xs text-blue-900 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-100"
                  onClick={() => void loadBoltNeighborhood(c.chunk_id)}
                >
                  Focus neighborhood (Bolt)
                </button>
              </li>
            ))}
          </ul>
        ) : null}
        {kgSub?.nodes?.length ? (
          <div className="flex flex-col gap-2">
            <h3 className="text-sm font-medium text-zinc-800 dark:text-zinc-200">Merged graph view</h3>
            <BoltFlow
              subgraph={kgSub}
              chunkKey={`kg:${kgChunks.map((c) => c.chunk_id).join("|").slice(0, 120)}`}
            />
          </div>
        ) : null}
      </section>

      {result?.answer ? (
        <section className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-700 dark:bg-zinc-900">
          <h3 className="text-sm font-medium text-zinc-700 dark:text-zinc-300">LLM answer</h3>
          <p className="mt-2 text-sm text-zinc-800 dark:text-zinc-200">{result.answer}</p>
        </section>
      ) : null}

      {result?.hits?.length ? (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-medium">Hits</h2>
          <ul className="flex flex-col gap-3">
            {result.hits.map((h) => (
              <li
                key={h.chunk_id}
                className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-950"
              >
                <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-zinc-500">
                  <span>{h.chunk_id.slice(0, 12)}…</span>
                  <span>score {h.score.toFixed(4)}</span>
                </div>
                <p className="mt-2 text-sm text-zinc-800 dark:text-zinc-200">{h.text_snippet}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    className="rounded-md border border-blue-300 bg-blue-50 px-3 py-1 text-xs text-blue-900 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-100"
                    onClick={() => void loadBoltNeighborhood(h.chunk_id)}
                  >
                    Load Neo4j neighborhood (Bolt)
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {(boltLoading || boltError || boltSub?.nodes?.length) && (
        <section className="flex flex-col gap-2">
          <h2 className="text-lg font-medium">Neighborhood (Bolt / Neo4j driver)</h2>
          <p className="text-xs text-zinc-500">
            <code className="rounded bg-zinc-100 px-1 dark:bg-zinc-800">POST /api/graph/bolt-neighborhood</code> — one
            chunk + video + entities. Requires <code className="rounded bg-zinc-100 px-1 dark:bg-zinc-800">NEO4J_URI</code>.
          </p>
          {boltLoading ? <p className="text-sm text-zinc-500">Loading…</p> : null}
          {boltError ? <p className="text-sm text-red-600 dark:text-red-400">{boltError}</p> : null}
          {boltSub?.nodes?.length && selectedChunkId ? (
            <BoltFlow subgraph={boltSub} chunkKey={selectedChunkId} />
          ) : null}
        </section>
      )}
        </>
      )}
    </div>
  );
}

type HealthTone = "ok" | "warn" | "error" | "off";

function ollamaTone(o: OllamaServiceHealth): HealthTone {
  if (!o.configured) return "off";
  if (!o.reachable) return "error";
  if (o.model_available === false) return "warn";
  return "ok";
}

function whisperTone(w: WhisperServiceHealth): HealthTone {
  if (!w.configured) return "off";
  if (!w.reachable) return "error";
  return "ok";
}

function ServiceHealthTile({
  title,
  tone,
  children,
}: {
  title: string;
  tone: HealthTone;
  children: React.ReactNode;
}) {
  const border =
    tone === "ok"
      ? "border-emerald-200 dark:border-emerald-800"
      : tone === "warn"
        ? "border-amber-200 dark:border-amber-800"
        : tone === "error"
          ? "border-rose-200 dark:border-rose-800"
          : "border-zinc-200 dark:border-zinc-700";
  const badge =
    tone === "ok"
      ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
      : tone === "warn"
        ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200"
        : tone === "error"
          ? "bg-rose-100 text-rose-900 dark:bg-rose-950 dark:text-rose-200"
          : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300";
  const label =
    tone === "ok" ? "OK" : tone === "warn" ? "Degraded" : tone === "error" ? "Unreachable" : "Not configured";
  return (
    <div className={`rounded-lg border bg-white p-3 dark:bg-zinc-950 ${border}`}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-medium text-zinc-800 dark:text-zinc-100">{title}</h3>
        <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${badge}`}>{label}</span>
      </div>
      <div className="mt-2 space-y-1 text-xs text-zinc-600 dark:text-zinc-400">{children}</div>
    </div>
  );
}

/** Remount when subgraph or selection changes so React Flow internal state resets. */
export function BoltFlow({
  subgraph,
  chunkKey,
  heightClassName,
}: {
  subgraph: GraphSubgraph;
  chunkKey: string;
  heightClassName?: string;
}) {
  const { nodes, edges } = subgraphToFlow(subgraph);
  const flowKey = `${chunkKey}:${subgraph.nodes.map((n) => String(n.id ?? "")).join("|")}`;
  return <RawFlowGraph key={flowKey} nodes={nodes} edges={edges} heightClassName={heightClassName} />;
}
