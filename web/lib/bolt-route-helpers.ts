import type { DatasetName } from "@/lib/mkgrag-types";
import { parseDatasetName } from "@/lib/mkgrag-types";

/** True when `req.json()` yielded a plain object (not null, not array). */
export function isBoltNeighborhoodJsonObject(body: unknown): body is Record<string, unknown> {
  return body !== null && typeof body === "object" && !Array.isArray(body);
}

export function chunkIdFromBoltNeighborhoodBody(body: Record<string, unknown>): string {
  return String(body.chunkId ?? "").trim();
}

export function datasetFromBoltNeighborhoodBody(body: Record<string, unknown>): DatasetName {
  return parseDatasetName(body.dataset);
}

export async function closeNeo4jDriverSafely(driver: { close: () => Promise<void> }): Promise<void> {
  try {
    await driver.close();
  } catch {
    /* Best-effort cleanup; Bolt driver close failures should not fail the HTTP handler. */
  }
}

const MAX_BOLT_TEXT_QUERY_LEN = 200;
const DEFAULT_BOLT_SEARCH_LIMIT = 15;
const MAX_BOLT_SEARCH_LIMIT = 50;

export function isBoltSearchJsonObject(body: unknown): body is Record<string, unknown> {
  return body !== null && typeof body === "object" && !Array.isArray(body);
}

/** Normalized substring search string for TranscriptChunk.text CONTAINS (min 2 chars). */
export function textQueryFromBoltSearchBody(body: Record<string, unknown>): string {
  const raw = String(body.textQuery ?? body.q ?? "").trim();
  if (raw.length > MAX_BOLT_TEXT_QUERY_LEN) {
    return raw.slice(0, MAX_BOLT_TEXT_QUERY_LEN);
  }
  return raw;
}

export function limitFromBoltSearchBody(body: Record<string, unknown>): number {
  const n = Number(body.limit);
  if (!Number.isFinite(n)) {
    return DEFAULT_BOLT_SEARCH_LIMIT;
  }
  return Math.max(1, Math.min(MAX_BOLT_SEARCH_LIMIT, Math.floor(n)));
}

const DEFAULT_FULL_GRAPH_CAP = 2000;
const MAX_FULL_GRAPH_CAP = 10000;

export function isBoltFullGraphJsonObject(body: unknown): body is Record<string, unknown> {
  return body !== null && typeof body === "object" && !Array.isArray(body);
}

/** Per-label cap for MATCH … RETURN … LIMIT (videos, chunks, entities, channels). */
export function fullGraphCapsFromBody(body: Record<string, unknown>): number {
  const n = Number(body.limitPerLabel ?? body.limit);
  if (!Number.isFinite(n)) {
    return DEFAULT_FULL_GRAPH_CAP;
  }
  return Math.max(1, Math.min(MAX_FULL_GRAPH_CAP, Math.floor(n)));
}
