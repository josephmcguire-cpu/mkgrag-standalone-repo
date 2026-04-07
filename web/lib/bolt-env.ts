import { NextResponse } from "next/server";

import { isNeo4jBoltAuthDisabledFromEnv } from "@/lib/bolt-driver";

export type ResolvedBoltEnv = {
  uri: string;
  user: string;
  password: string;
  database: string;
  authDisabled: boolean;
};

/** Read Bolt settings the same way route handlers do (optional `env` for tests). */
export function resolveBoltEnv(env: NodeJS.ProcessEnv = process.env): ResolvedBoltEnv {
  return {
    uri: env.NEO4J_URI?.trim() ?? "",
    user: env.NEO4J_USER?.trim() || "neo4j",
    password: env.NEO4J_PASSWORD ?? "",
    database: env.NEO4J_DATABASE?.trim() || "neo4j",
    authDisabled: isNeo4jBoltAuthDisabledFromEnv(env),
  };
}

/**
 * Fail fast when URI is missing or password auth is expected but the password is empty.
 * Avoids a vague Neo4j "Unauthorized" when `web/.env.local` drifted from the repo `.env`.
 */
export function boltConnectPreflightResponse(cfg: ResolvedBoltEnv): NextResponse | null {
  if (!cfg.uri) {
    return NextResponse.json(
      {
        error: "Bolt not configured",
        detail: "Set NEO4J_URI (e.g. bolt://127.0.0.1:17687).",
      },
      { status: 503 },
    );
  }
  if (!cfg.authDisabled && cfg.password.trim() === "") {
    return NextResponse.json(
      {
        error: "Neo4j Bolt credentials incomplete",
        detail:
          "NEO4J_PASSWORD is empty while password auth is enabled. Set it to match Docker NEO4J_AUTH (default neo4j/mkgraglocal), or run `make dev-setup` to sync NEO4J_* from the repo root .env into web/.env.local.",
        hint:
          "If Neo4j uses NEO4J_AUTH=none on a fresh data volume, set NEO4J_BOLT_AUTH_DISABLED=1 in web/.env.local (and root .env) instead of a password.",
      },
      { status: 503 },
    );
  }
  return null;
}
