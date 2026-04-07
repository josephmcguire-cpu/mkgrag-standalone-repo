/** Base URL for the FastAPI MKGRAG API (browser; used by GraphRagExplorer). */
export function mkgragApiBaseUrl(): string {
  const b = process.env.NEXT_PUBLIC_MKGRAG_API_URL?.replace(/\/$/, "") ?? "";
  return b || "http://127.0.0.1:8088";
}
