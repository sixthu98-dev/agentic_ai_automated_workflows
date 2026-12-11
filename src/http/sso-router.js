import { Router } from "express";
import { randomUUID } from "node:crypto";
import { constantTimeEqual } from "../security/crypto.js";
import { establishAuthenticatedSession, destroyAuthenticatedSession } from "../services/session-manager.js";
import { SsoError } from "../errors.js";
function requireAuthentication(config) {
  return async (request, response, next) => {
    const auth = request.session && request.session.auth;
    if (!auth) return response.status(401).json({ error: "unauthenticated" });
    const absoluteAge = Date.now() - Number(auth.authenticatedAt || 0);
    if (!Number.isFinite(absoluteAge) || absoluteAge > config.sessionAbsoluteSeconds * 1000) {
      try { await destroyAuthenticatedSession(request); }
      catch { return response.status(503).json({ error: "session_unavailable" }); }
      response.clearCookie(config.sessionCookieName, cookieOptions(config));
      return response.status(401).json({ error: "session_expired" });
    }
    auth.lastActivityAt = Date.now();
    return next();
  };
}
function cookieOptions(config) {
  return {
    path: "/", httpOnly: true, secure: config.sessionCookieSecure,
    sameSite: config.sessionCookieSameSite, domain: config.sessionCookieDomain
  };
}
function requireCsrf(request, response, next) {
  const expected = request.session && request.session.csrfToken;
  const supplied = request.get("x-csrf-token");
  if (!expected || !constantTimeEqual(expected, supplied)) return response.status(403).json({ error: "csrf_validation_failed" });
  return next();
}
function readSingleQueryValue(value) {
  return typeof value === "string" ? value : undefined;
}
export function createSsoRouter({ config, orchestrator, authorizationService, protectedResourceHandler }) {
  const router = Router();
  const requireAuth = requireAuthentication(config);
  router.get("/auth/sso/login/:providerKey", async (request, response) => {
    // Persist the pre-authentication browser session before creating state or building a redirect.
    request.session.loginFlowStartedAt = Date.now();
    await new Promise((resolve, reject) => request.session.save((error) => error ? reject(error) : resolve()));
    const authorizationUrl = await orchestrator.beginLogin({
      providerKey: request.params.providerKey, sessionId: request.sessionID
    });
    response.redirect(302, authorizationUrl);
  });
  router.get("/auth/sso/callback", async (request, response) => {
    const identity = await orchestrator.completeCallback({
      state: readSingleQueryValue(request.query.state),
      code: readSingleQueryValue(request.query.code),
      providerError: readSingleQueryValue(request.query.error),
      sessionId: request.sessionID
    });
    try { await establishAuthenticatedSession(request, identity); }
    catch {
      try { await destroyAuthenticatedSession(request); } catch { /* fail closed */ }
      throw new SsoError("SESSION_CREATION_FAILED", 503);
    }
    response.redirect(303, "/");
  });
  router.get("/auth/session", requireAuth, (request, response) => {
    response.json({
      userId: request.session.auth.userId,
      tenantId: request.session.auth.tenantId,
      provider: request.session.auth.provider,
      csrfToken: request.session.csrfToken
    });
  });
  router.post("/auth/logout", requireAuth, requireCsrf, async (request, response) => {
    try { await destroyAuthenticatedSession(request); }
    catch { throw new SsoError("SESSION_DESTRUCTION_FAILED", 503); }
    response.clearCookie(config.sessionCookieName, cookieOptions(config));
    response.status(204).end();
  });
  router.get("/api/resources/:resource/:operation", requireAuth, async (request, response) => {
    const allowed = await authorizationService.isAllowed({
      identity: request.session.auth, resource: request.params.resource, operation: request.params.operation
    });
    if (!allowed) return response.status(403).json({ error: "forbidden" });
    const result = await protectedResourceHandler({
      identity: request.session.auth, resource: request.params.resource,
      operation: request.params.operation, requestId: randomUUID()
    });
    return response.json(result);
  });
  return router;
}
