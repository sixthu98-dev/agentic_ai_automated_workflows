import session from "express-session";
import request from "supertest";
import { createApp } from "../src/app.js";
import { sha256 } from "../src/security/crypto.js";
import { StateBindingError } from "../src/errors.js";
export class MemoryLoginTransactionStore {
  constructor(now = () => Date.now()) { this.records = new Map(); this.now = now; }
  async create(state, transaction) { this.records.set(sha256(state), structuredClone(transaction)); }
  async consume(state, sessionId) {
    const key = sha256(state);
    const transaction = this.records.get(key);
    if (!transaction) return null;
    if (transaction.sessionBinding !== sha256(sessionId)) throw new StateBindingError();
    this.records.delete(key);
    if (transaction.expiresAt <= this.now()) return null;
    return { ...transaction, consumed: true };
  }
}
export function createHarness(options = {}) {
  const now = options.now || (() => Date.now());
  const stateStore = new MemoryLoginTransactionStore(now);
  const sessionStore = options.sessionStore || new session.MemoryStore();
  const calls = { authorization: 0, exchange: 0, identity: 0, handler: 0 };
  const events = [];
  const config = {
    nodeEnv: "test", workosClientId: "client-fixture",
    workosRedirectUri: "http://localhost:3000/auth/sso/callback", stateTtlSeconds: 300,
    sessionSecret: "test-session-secret-at-least-32-characters-long",
    sessionCookieName: "test.sid", sessionCookieSecure: false, sessionCookieSameSite: "lax",
    sessionCookieDomain: undefined, sessionIdleSeconds: 1800, sessionAbsoluteSeconds: 28800, trustProxy: false,
    connections: { primary: { key: "primary", connectionId: "conn-fixture-alpha", organizationId: "org-fixture-alpha" } },
    organizationTenantMap: { "org-fixture-alpha": "tenant-alpha" }
  };
  const defaultProfile = {
    id: "profile-alpha", organizationId: "org-fixture-alpha",
    connectionId: "conn-fixture-alpha", email: "alpha@example.invalid"
  };
  const workosAdapter = {
    getAuthorizationUrl({ connectionId, state }) {
      calls.authorization += 1;
      const url = new URL("https://api.workos.com/sso/authorize");
      url.searchParams.set("connection", connectionId);
      url.searchParams.set("client_id", config.workosClientId);
      url.searchParams.set("redirect_uri", config.workosRedirectUri);
      url.searchParams.set("state", state);
      return url.toString();
    },
    async exchangeCode(code) {
      calls.exchange += 1;
      if (options.exchangeError) throw options.exchangeError;
      const profile = options.profileForCode ? options.profileForCode(code) : (options.profileOverride || defaultProfile);
      return { profile };
    }
  };
  const identityRepository = {
    async resolveIdentity({ profileId, tenantId }) {
      calls.identity += 1;
      if (options.identityError) throw options.identityError;
      if (options.identityOverride) return options.identityOverride;
      return { userId: profileId === "profile-beta" ? "user-beta" : "user-alpha", tenantId };
    },
    async isAuthorized({ userId, tenantId, resource, operation }) {
      return Boolean(options.allowAll ||
        (userId === "user-alpha" && tenantId === "tenant-alpha" && resource === "orders" && operation === "read"));
    }
  };
  const auditSink = {
    async write(event) {
      if (options.auditError) throw options.auditError;
      events.push(event);
    }
  };
  const app = createApp({
    config, workosAdapter, transactionStore: stateStore, sessionStore, identityRepository, auditSink, now,
    readinessCheck: async () => {
      if (options.readinessError) throw options.readinessError;
    },
    protectedResourceHandler: async ({ resource, operation }) => {
      calls.handler += 1;
      return { resource, operation, allowed: true };
    }
  });
  return { app, config, calls, events, stateStore, sessionStore, identityRepository, createAgent: () => request.agent(app) };
}
export async function startLogin(agent, providerKey = "primary") {
  const response = await agent.get("/auth/sso/login/" + providerKey).expect(302);
  return { response, state: new URL(response.headers.location).searchParams.get("state") };
}
export function cookieValue(setCookie, name) {
  const header = Array.isArray(setCookie) ? setCookie[0] : setCookie;
  const prefix = name + "=";
  return String(header || "").split(";")[0].startsWith(prefix) ? String(header).split(";")[0].slice(prefix.length) : "";
}
