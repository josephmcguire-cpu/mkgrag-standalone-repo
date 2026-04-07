import neo4j, { type Driver } from "neo4j-driver";

function neo4jBoltAuthDisabled(env: NodeJS.ProcessEnv): boolean {
  const v = (env.NEO4J_BOLT_AUTH_DISABLED ?? "").trim().toLowerCase();
  return v === "1" || v === "true" || v === "yes" || v === "on";
}

/** Align with Python ``Settings.neo4j_bolt_auth_disabled`` / ``NEO4J_BOLT_AUTH_DISABLED``.*/
export function isNeo4jBoltAuthDisabledFromEnv(env: NodeJS.ProcessEnv = process.env): boolean {
  return neo4jBoltAuthDisabled(env);
}

/** Bolt driver: basic auth unless ``NEO4J_BOLT_AUTH_DISABLED`` (server auth must be off). */
export function createBoltDriver(
  uri: string,
  user: string,
  password: string,
  env: NodeJS.ProcessEnv = process.env,
): Driver {
  if (neo4jBoltAuthDisabled(env)) {
    return neo4j.driver(uri);
  }
  return neo4j.driver(uri, neo4j.auth.basic(user, password));
}
