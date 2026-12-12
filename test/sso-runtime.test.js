import test from "node:test";
import assert from "node:assert/strict";
import { createHarness, startLogin, cookieValue } from "./helpers.js";
test("SSO-001 creates unique state and uses trusted connection parameters", async () => {
  const h = createHarness(); const agent = h.createAgent();
  const first = await startLogin(agent); const second = await startLogin(agent);
  assert.equal(h.calls.authorization, 2); assert.ok(first.state && first.state.length >= 32);
  assert.notEqual(first.state, second.state);
  const url = new URL(first.response.headers.location);
  assert.equal(url.searchParams.get("connection"), "conn-fixture-alpha");
  assert.equal(url.searchParams.get("client_id"), "client-fixture");
});
test("SSO-002 rejects an unallowlisted provider before WorkOS URL generation", async () => {
  const h = createHarness();
  await h.createAgent().get("/auth/sso/login/untrusted").expect(400);
  assert.equal(h.calls.authorization, 0); assert.equal(h.stateStore.records.size, 0);
});
test("SSO-003 consumes state but rejects a callback without an authorization code", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state)).expect(400);
  assert.equal(h.calls.exchange, 0); await agent.get("/auth/session").expect(401);
});
test("SSO-004 consumes state for provider-error callbacks and rejects replay", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  const path = "/auth/sso/callback?error=access_denied&state=" + encodeURIComponent(state);
  await agent.get(path).expect(400); await agent.get(path).expect(401);
  assert.equal(h.calls.exchange, 0); await agent.get("/auth/session").expect(401);
});
test("SSO-005 rejects missing, tampered, cross-session, and expired state", async () => {
  let clock = 1000000; const h = createHarness({ now: () => clock });
  const owner = h.createAgent(); const outsider = h.createAgent(); const { state } = await startLogin(owner);
  await owner.get("/auth/sso/callback").expect(401);
  await owner.get("/auth/sso/callback?state=" + "x".repeat(43)).expect(401);
  await outsider.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=x").expect(401);
  clock += 301000;
  await owner.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=x").expect(401);
  assert.equal(h.calls.exchange, 0);
});
test("SSO-006 rejects organization mismatch before identity mapping or session creation", async () => {
  const h = createHarness({ profileOverride: {
    id: "profile-alpha", organizationId: "org-fixture-other", connectionId: "conn-fixture-alpha"
  }});
  const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(401);
  assert.equal(h.calls.identity, 0); await agent.get("/auth/session").expect(401);
});
test("SSO-007 isolates two concurrent request-scoped user sessions", async () => {
  const h = createHarness({ profileForCode: (code) => ({
    id: code === "code-beta" ? "profile-beta" : "profile-alpha",
    organizationId: "org-fixture-alpha", connectionId: "conn-fixture-alpha"
  })});
  const alpha = h.createAgent(); const beta = h.createAgent();
  const started = await Promise.all([startLogin(alpha), startLogin(beta)]);
  const callbacks = await Promise.all([
    alpha.get("/auth/sso/callback?state=" + encodeURIComponent(started[0].state) + "&code=code-alpha"),
    beta.get("/auth/sso/callback?state=" + encodeURIComponent(started[1].state) + "&code=code-beta")
  ]);
  assert.deepEqual(callbacks.map((item) => item.status), [303, 303]);
  const sessions = await Promise.all([alpha.get("/auth/session"), beta.get("/auth/session")]);
  assert.equal(sessions[0].body.userId, "user-alpha"); assert.equal(sessions[1].body.userId, "user-beta");
  assert.notEqual(sessions[0].body.csrfToken, sessions[1].body.csrfToken);
});
test("SSO-008 denies protected access without an authenticated session", async () => {
  const h = createHarness(); await h.createAgent().get("/api/resources/orders/read").expect(401);
  assert.equal(h.calls.handler, 0);
});
test("SSO-009 denies a resource operation when the authenticated actor lacks permission", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(303);
  await agent.get("/api/resources/orders/admin").expect(403);
  assert.equal(h.calls.handler, 0); await agent.get("/auth/session").expect(200);
});
test("SSO-010 logout destroys the server session and expires its cookie", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(303);
  const current = await agent.get("/auth/session").expect(200);
  const logout = await agent.post("/auth/logout").set("x-csrf-token", current.body.csrfToken).expect(204);
  assert.ok((logout.headers["set-cookie"] || []).length > 0); await agent.get("/auth/session").expect(401);
});
test("SSO-011 maps WorkOS timeouts to a controlled failure without a session", async () => {
  const h = createHarness({ exchangeError: new Error("simulated timeout") });
  const agent = h.createAgent(); const { state } = await startLogin(agent);
  const response = await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid");
  assert.equal(response.status, 502); assert.equal(response.body.error, "service_unavailable");
  await agent.get("/auth/session").expect(401);
});
test("SSO-012 rejects a failed authorization-code exchange and prevents callback retry", async () => {
  const h = createHarness({ exchangeError: new Error("invalid_grant") });
  const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=expired").expect(502);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=expired").expect(401);
  assert.equal(h.calls.exchange, 1); await agent.get("/auth/session").expect(401);
});
test("SSO-013 rotates the session identifier after successful authentication", async () => {
  const h = createHarness(); const agent = h.createAgent(); const started = await startLogin(agent);
  const before = cookieValue(started.response.headers["set-cookie"], h.config.sessionCookieName);
  const callback = await agent.get("/auth/sso/callback?state=" + encodeURIComponent(started.state) + "&code=valid");
  assert.equal(callback.status, 303);
  const after = cookieValue(callback.headers["set-cookie"], h.config.sessionCookieName);
  assert.ok(before); assert.ok(after); assert.notEqual(before, after);
});
test("SSO-014 concurrent replay of one state permits at most one code exchange", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  const path = "/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid";
  const results = await Promise.all([agent.get(path), agent.get(path)]);
  assert.equal(results.filter((item) => item.status === 303).length, 1);
  assert.equal(results.filter((item) => item.status === 401).length, 1); assert.equal(h.calls.exchange, 1);
});
test("SSO-015 rejects a local identity link mapped to a different tenant", async () => {
  const h = createHarness({ identityOverride: { userId: "user-alpha", tenantId: "tenant-beta" }});
  const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(401);
  await agent.get("/auth/session").expect(401);
});
test("SSO-016 rejects callback when its initiating browser session is missing", async () => {
  const h = createHarness(); const owner = h.createAgent(); const outsider = h.createAgent();
  const { state } = await startLogin(owner);
  await outsider.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(401);
  assert.equal(h.calls.exchange, 0);
});
test("SSO-017 fails closed when the session store is unavailable", async () => {
  const brokenStore = {
    get(_id, callback) { callback(new Error("store unavailable")); },
    set(_id, _value, callback) { callback(new Error("store unavailable")); },
    destroy(_id, callback) { callback(new Error("store unavailable")); },
    touch(_id, _value, callback) { callback(new Error("store unavailable")); },
    on() {}, emit() {}
  };
  const h = createHarness({ sessionStore: brokenStore });
  const response = await h.createAgent().get("/auth/sso/login/primary");
  assert.equal(response.status, 503); assert.equal(h.calls.authorization, 0); assert.equal(h.stateStore.records.size, 0);
});
test("SSO-019 rejects malformed WorkOS profiles before local identity resolution", async () => {
  const variants = [
    { id: "", organizationId: "org-fixture-alpha", connectionId: "conn-fixture-alpha" },
    { id: "profile-alpha", organizationId: "", connectionId: "conn-fixture-alpha" },
    { id: "profile-alpha", organizationId: "org-fixture-alpha", connectionId: "" }
  ];
  for (const profileOverride of variants) {
    const h = createHarness({ profileOverride }); const agent = h.createAgent(); const { state } = await startLogin(agent);
    await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(401);
    assert.equal(h.calls.identity, 0); await agent.get("/auth/session").expect(401);
  }
});
test("SSO-020 keeps authentication valid but denies unauthorized business resource access", async () => {
  const h = createHarness(); const agent = h.createAgent(); const { state } = await startLogin(agent);
  await agent.get("/auth/sso/callback?state=" + encodeURIComponent(state) + "&code=valid").expect(303);
  await agent.get("/api/resources/orders/admin").expect(403); await agent.get("/auth/session").expect(200);
  assert.equal(h.calls.handler, 0);
});
