import { NextResponse } from "next/server";

const NEO4J_UNAUTHORIZED = "Neo.ClientError.Security.Unauthorized";

/**
 * Duck-type Neo4j driver errors so route tests can `vi.mock("neo4j-driver")` without exporting `Neo4jError`.
 * Real `Neo4jError` instances set `name === "Neo4jError"` and `code`.
 */
export function isNeo4jUnauthorizedError(e: unknown): boolean {
  if (typeof e !== "object" || e === null) {
    return false;
  }
  const rec = e as { name?: unknown; code?: unknown };
  return rec.name === "Neo4jError" && rec.code === NEO4J_UNAUTHORIZED;
}

/** JSON body for Bolt route handlers when Neo4j rejects credentials (still HTTP 502 for API stability). */
export function neo4jAuthFailurePayload(detail: string): Record<string, string> {
  return {
    error: "Neo4j authentication failed",
    detail,
    code: "neo4j_unauthorized",
    hint:
      "Use the same NEO4J_USER / NEO4J_PASSWORD in web/.env.local as Docker NEO4J_AUTH (default neo4j/mkgraglocal). If you changed compose env after the DB was created, the password is stored in the data volume—remove the volume or use the real password. Run `make dev-setup` to copy NEO4J_* from the repo root .env into web/.env.local. If the server has auth disabled (NEO4J_AUTH=none on a fresh volume), set NEO4J_BOLT_AUTH_DISABLED=1.",
  };
}

/** Extra bullets when ``detail`` / env suggest a common misconfiguration (testable, no secrets). */
export function contextualUnauthorizedHints(detail: string, env: NodeJS.ProcessEnv): string[] {
  const hints: string[] = [];
  if (/scheme ['']none[''] is only allowed when auth is disabled/i.test(detail)) {
    hints.push(
      "Neo4j has password authentication enabled. Unset NEO4J_BOLT_AUTH_DISABLED and set NEO4J_USER / NEO4J_PASSWORD to match the database (Docker: NEO4J_AUTH on first run; volumes keep that password).",
    );
    return hints;
  }

  const uri = (env.NEO4J_URI ?? "").trim();
  if (/(^|[/@])localhost:7687(\/|$|\?)/i.test(uri) || /(:|\/)127\.0\.0\.1:7687(\/|$|\?)/i.test(uri)) {
    hints.push(
      "This repo's docker-compose publishes Bolt on host port 17687 by default (bolt://127.0.0.1:17687), not 7687. Port 7687 is often a different Neo4j instance with its own password.",
    );
  }

  const pwd = (env.NEO4J_PASSWORD ?? "").trim();
  const ad = (env.NEO4J_BOLT_AUTH_DISABLED ?? "").trim().toLowerCase();
  const authDisabled = ad === "1" || ad === "true" || ad === "yes" || ad === "on";
  if (pwd !== "" && !authDisabled) {
    hints.push(
      "If this DB was created with NEO4J_AUTH=none, set NEO4J_BOLT_AUTH_DISABLED=1 and clear NEO4J_PASSWORD. If it uses a password, NEO4J_PASSWORD must match that volume (wrong password also yields Unauthorized).",
    );
  }

  return hints;
}

export function neo4jUnauthorizedJsonBody(
  detail: string,
  env: NodeJS.ProcessEnv = process.env,
): Record<string, string | string[]> {
  const base = neo4jAuthFailurePayload(detail);
  const hints = contextualUnauthorizedHints(detail, env);
  return hints.length === 0 ? base : { ...base, hints };
}

/** Map driver / session errors to JSON responses for Bolt route handlers. */
export function boltUpstreamErrorResponse(
  e: unknown,
  env: NodeJS.ProcessEnv = process.env,
): NextResponse {
  const message = e instanceof Error ? e.message : String(e);
  if (isNeo4jUnauthorizedError(e)) {
    return NextResponse.json(neo4jUnauthorizedJsonBody(message, env), { status: 502 });
  }
  return NextResponse.json({ error: "Bolt query failed", detail: message }, { status: 502 });
}
