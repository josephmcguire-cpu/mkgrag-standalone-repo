/** DTOs aligned with mkgrag_rag.models (FastAPI JSON). */

export type DatasetName = "small" | "medium" | "large" | "catalog";

const DATASET_NAMES: readonly DatasetName[] = ["small", "medium", "large", "catalog"];

export function parseDatasetName(raw: unknown, fallback: DatasetName = "small"): DatasetName {
  const s = String(raw ?? "").trim().toLowerCase();
  if ((DATASET_NAMES as readonly string[]).includes(s)) {
    return s as DatasetName;
  }
  return fallback;
}

/** Which text is embedded for retrieval (separate vectors per mode; missing modes are computed on demand). */
export type EmbeddingMode = "transcript" | "metadata" | "full";

export type GraphRagSearchRequest = {
  query: string;
  top_k?: number;
  dataset?: DatasetName;
  entity_filters?: string[];
  include_llm_answer?: boolean;
  embedding_mode?: EmbeddingMode;
};

export type SegmentHit = {
  chunk_id: string;
  video_id: string;
  start_sec: number;
  end_sec: number;
  text_snippet: string;
  score: number;
  vector_distance: number;
  graph_boost?: number;
  webpage_url?: string;
};

export type GraphSubgraph = {
  nodes: Array<Record<string, unknown>>;
  edges: Array<Record<string, unknown>>;
};

export type GraphRagSearchResponse = {
  hits: SegmentHit[];
  answer?: string | null;
  debug?: Record<string, unknown> | null;
  embedding_mode?: EmbeddingMode | null;
  embedding_prepare_seconds?: number | null;
  chunks_embedded?: number | null;
};

export type OllamaServiceHealth = {
  configured: boolean;
  base_url: string;
  model: string;
  reachable: boolean;
  model_available: boolean | null;
  detail: string | null;
};

export type WhisperServiceHealth = {
  configured: boolean;
  base_url: string;
  health_path: string;
  reachable: boolean;
  http_status: number | null;
  detail: string | null;
};

export type GraphRagHealth = {
  backend: string;
  chunk_count: number;
  dataset_default: string;
  ollama: OllamaServiceHealth;
  whisper: WhisperServiceHealth;
};
