import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { WorkOS } from "@workos-inc/node";
test("COMPAT-001 pins a Node runtime supported by the selected WorkOS SDK", () => {
  const [major, minor] = process.versions.node.split(".").map(Number);
  assert.ok(major > 22 || (major === 22 && minor >= 11));
  assert.equal(process.versions.node, "22.16.0");
});
test("COMPAT-002 selected WorkOS SDK exposes standalone SSO APIs", () => {
  const client = new WorkOS("sk_test_not_a_real_key", { maxRetries: 0, timeout: 1000 });
  assert.equal(typeof client.sso.getAuthorizationUrl, "function");
  assert.equal(typeof client.sso.getProfileAndToken, "function");
});
test("COMPAT-003 committed npm lockfile matches the exact package manifest", async () => {
  const manifest = JSON.parse(await readFile(new URL("../package.json", import.meta.url), "utf8"));
  const lock = JSON.parse(await readFile(new URL("../package-lock.json", import.meta.url), "utf8"));
  assert.equal(lock.lockfileVersion, 3);
  assert.deepEqual(lock.packages[""].dependencies, manifest.dependencies);
  assert.deepEqual(lock.packages[""].devDependencies, manifest.devDependencies);
  assert.equal(lock.packages["node_modules/@workos-inc/node"].version, manifest.dependencies["@workos-inc/node"]);
  assert.equal(lock.packages["node_modules/playwright"].version, manifest.devDependencies.playwright);
});
test("SEC-CONFIG-001 rejects incomplete organization-to-tenant mappings", async () => {
  const { loadConfig } = await import("../src/config.js");
  const env = {
    NODE_ENV: "production", SESSION_SECRET: "production-session-secret-long-enough-000000",
    SSO_CONNECTIONS_JSON: '[{"key":"primary","connectionId":"conn_fixture","organizationId":"org_unmapped"}]',
    SSO_ORGANIZATION_TENANT_MAP: "{}", SESSION_COOKIE_SECURE: "true", SESSION_COOKIE_SAME_SITE: "lax",
    SSO_STATE_TTL_SECONDS: "300", SESSION_IDLE_TIMEOUT_SECONDS: "1800",
    SESSION_ABSOLUTE_TIMEOUT_SECONDS: "28800", TRUST_PROXY: "true",
    WORKOS_API_KEY: "sk_fixture_not_real", WORKOS_CLIENT_ID: "client_fixture",
    WORKOS_REDIRECT_URI: "https://example.invalid/auth/sso/callback", WORKOS_API_TIMEOUT_MS: "10000",
    REDIS_URL: "redis://127.0.0.1:6379", DATABASE_URL: "postgres://invalid"
  };
  assert.throws(() => loadConfig(env), /trusted local tenant/);
});

test("SEC-CONFIG-002 rejects insecure HTTP callback URIs in production", async () => {
  const { loadConfig } = await import("../src/config.js");
  const env = {
    NODE_ENV: "production", SESSION_SECRET: "production-session-secret-long-enough-000000",
    SSO_CONNECTIONS_JSON: '[{"key":"primary","connectionId":"conn_fixture","organizationId":"org_fixture"}]',
    SSO_ORGANIZATION_TENANT_MAP: '{"org_fixture":"tenant_fixture"}',
    SESSION_COOKIE_SECURE: "true", SESSION_COOKIE_SAME_SITE: "lax",
    SSO_STATE_TTL_SECONDS: "300", SESSION_IDLE_TIMEOUT_SECONDS: "1800",
    SESSION_ABSOLUTE_TIMEOUT_SECONDS: "28800", TRUST_PROXY: "true",
    WORKOS_API_KEY: "sk_fixture_not_real", WORKOS_CLIENT_ID: "client_fixture",
    WORKOS_REDIRECT_URI: "http://127.0.0.1:3000/auth/sso/callback",
    WORKOS_API_TIMEOUT_MS: "10000", REDIS_URL: "redis://127.0.0.1:6379",
    DATABASE_URL: "postgres://invalid"
  };
  assert.throws(() => loadConfig(env), /HTTPS WorkOS callback URI/);
});
test("SEC-LOG-001 orchestrator does not serialize provider secrets or raw callback values", async () => {
  const source = await readFile(new URL("../src/services/sso-orchestrator.js", import.meta.url), "utf8");
  assert.doesNotMatch(source, /console\.(log|error).*code/);
  assert.doesNotMatch(source, /accessToken\s*:/);
  assert.doesNotMatch(source, /apiKey\s*:/);
});
