/**
 * CRUX — frontend/backend contract check.
 *
 * Extracts every endpoint the API client calls from lib/api.ts and asserts each
 * one exists in the backend's OpenAPI schema with the same method. This catches
 * the integration bugs typechecking cannot: a renamed route, a wrong verb, a
 * typo'd path segment.
 *
 *   node scripts/check-api-contract.mjs [--base-url http://localhost:8000]
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const API_CLIENT = resolve(here, "..", "lib", "api.ts");

const baseArg = process.argv.indexOf("--base-url");
const BASE_URL =
  (baseArg !== -1 && process.argv[baseArg + 1]) ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000";

// Matches get<T>("/path"), post("/path", …), patch(`/teams/${x}/board`), del(…)
const CALL_RE =
  /\b(get|post|patch|del)\s*(?:<[^>]*>)?\s*\(\s*(`[^`]*`|"[^"]*"|'[^']*')/g;

const METHOD_MAP = { get: "get", post: "post", patch: "patch", del: "delete" };

function normalisePath(raw) {
  // Strip quotes/backticks, then replace ${...} interpolations with the
  // OpenAPI placeholder shape so paths can be compared structurally.
  const literal = raw.slice(1, -1);
  return literal.replace(/\$\{[^}]*\}/g, "{}");
}

function templatise(openApiPath) {
  return openApiPath.replace(/\{[^}]*\}/g, "{}");
}

async function main() {
  const source = readFileSync(API_CLIENT, "utf8");

  const calls = [];
  for (const match of source.matchAll(CALL_RE)) {
    const method = METHOD_MAP[match[1]];
    const path = normalisePath(match[2]);
    // Skip the generic helper definitions at the top of the file.
    if (!path.startsWith("/")) continue;
    calls.push({ method, path, raw: match[2].slice(1, -1) });
  }

  if (calls.length === 0) {
    console.error("No API calls found — did lib/api.ts change shape?");
    process.exit(2);
  }

  let spec;
  try {
    const response = await fetch(`${BASE_URL}/openapi.json`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    spec = await response.json();
  } catch (error) {
    console.error(`\nCould not read ${BASE_URL}/openapi.json — is the API running?`);
    console.error(`  ${error.message}\n`);
    process.exit(2);
  }

  // Build a lookup of "METHOD /templated/path" from the OpenAPI schema.
  const available = new Set();
  for (const [path, operations] of Object.entries(spec.paths ?? {})) {
    const withoutPrefix = path.replace(/^\/api\/v1/, "");
    for (const method of Object.keys(operations)) {
      available.add(`${method.toLowerCase()} ${templatise(withoutPrefix)}`);
    }
  }

  const seen = new Set();
  const missing = [];
  let checked = 0;

  for (const call of calls) {
    const key = `${call.method} ${call.path}`;
    if (seen.has(key)) continue;
    seen.add(key);
    checked += 1;
    if (!available.has(key)) missing.push(call);
  }

  console.log(`\nChecked ${checked} unique endpoints against ${BASE_URL}/openapi.json`);

  if (missing.length) {
    console.error(`\n${missing.length} frontend call(s) have no matching backend route:\n`);
    for (const call of missing) {
      console.error(`  ${call.method.toUpperCase().padEnd(6)} ${call.raw}`);
    }
    console.error("");
    process.exit(1);
  }

  console.log("All frontend API calls match a backend route.\n");
}

main();
