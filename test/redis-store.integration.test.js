import test from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import request from "supertest";
import { createClient } from "redis";
import { RedisLoginTransactionStore, RedisSessionStore } from "../src/infrastructure/redis-stores.js";
import { createApp } from "../src/app.js";
const redisUrl = process.env.TEST_REDIS_URL;
test("SSO-018 Redis transaction and session stores are shared across two app instances", { skip: !redisUrl }, async () => {
  const suffix = randomUUID();
  const clientA = createClient({ url: redisUrl }); const clientB = createClient({ url: redisUrl });
  await Promise.all([clientA.connect(), clientB.connect()]);
  const config = {
    nodeEnv: "test", workosClientId: "client-fixture", workosRedirectUri: "http://localhost/auth/sso/callback",
    stateTtlSeconds: 300, sessionSecret: "integration-secret-long-enough-for-tests-000000",
    sessionCookieName: "redis.sid", sessionCookieSecure: false, sessionCookieSameSite: "lax",
    sessionIdleSeconds: 1800, sessionAbsoluteSeconds: 28800, trustProxy: false,
    connections: { primary: { key: "primary", connectionId: "conn-fixture", organizationId: "org-fixture" } },
    organizationTenantMap: { "org-fixture": "tenant-fixture" }
  };
  const audit = { write: async () => {} };
  const repo = {
    resolveIdentity: async () => ({ userId: "user-fixture", tenantId: "tenant-fixture" }),
    isAuthorized: async () => true
  };
  const adapter = {
    getAuthorizationUrl: ({ state }) => "https://api.workos.com/sso/authorize?state=" + encodeURIComponent(state),
    exchangeCode: async () => ({ profile: { id: "profile-fixture", organizationId: "org-fixture", connectionId: "conn-fixture" } })
  };
  const txPrefix = "test:tx:" + suffix + ":";
  const sessionPrefix = "test:sessions:" + suffix + ":";
  const appA = createApp({
    config, workosAdapter: adapter,
    transactionStore: new RedisLoginTransactionStore(clientA, { prefix: txPrefix }),
    sessionStore: new RedisSessionStore(clientA, { prefix: sessionPrefix }),
    identityRepository: repo, auditSink: audit
  });
  const appB = createApp({
    config, workosAdapter: adapter,
    transactionStore: new RedisLoginTransactionStore(clientB, { prefix: txPrefix }),
    sessionStore: new RedisSessionStore(clientB, { prefix: sessionPrefix }),
    identityRepository: repo, auditSink: audit
  });
  try {
    const start = await request(appA).get("/auth/sso/login/primary").expect(302);
    const cookie = start.headers["set-cookie"][0].split(";")[0];
    const state = new URL(start.headers.location).searchParams.get("state");
    const callback = await request(appB).get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid")
      .set("Cookie", cookie).expect(303);
    const newCookie = callback.headers["set-cookie"][0].split(";")[0];
    const authenticated = await request(appB).get("/auth/session").set("Cookie", newCookie).expect(200);
    assert.equal(authenticated.body.userId, "user-fixture");
    await request(appA).get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid")
      .set("Cookie", cookie).expect(401);
  } finally {
    for await (const key of clientA.scanIterator({ MATCH: txPrefix + "*" })) await clientA.del(key);
    for await (const key of clientA.scanIterator({ MATCH: sessionPrefix + "*" })) await clientA.del(key);
    await Promise.all([clientA.quit(), clientB.quit()]);
  }
});
