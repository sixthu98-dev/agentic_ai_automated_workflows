import express from "express";
import session from "express-session";
import { IplDecisionEngine } from "./governance/ipl.js";
import { ToolGovernanceGateway } from "./governance/tool-governance-gateway.js";
import { SsoOrchestrator } from "./services/sso-orchestrator.js";
import { ApplicationAuthorizationService } from "./services/application-authorization.js";
import { createSsoRouter } from "./http/sso-router.js";
export function createApp({
  config, workosAdapter, transactionStore, sessionStore, identityRepository, auditSink,
  now = () => Date.now(),
  readinessCheck = async () => { throw new Error("Readiness dependency checks are not configured"); },
  protectedResourceHandler = async ({ resource, operation }) => ({ resource, operation, allowed: true })
}) {
  if (!config || !workosAdapter || !transactionStore || !sessionStore || !identityRepository || !auditSink) {
    throw new Error("Runtime dependencies must be explicitly supplied");
  }
  const ipl = new IplDecisionEngine(config);
  const gateway = new ToolGovernanceGateway({ ipl, auditSink });
  const orchestrator = new SsoOrchestrator({
    config, workosAdapter, transactionStore, identityRepository, auditSink, ipl, gateway, now
  });
  const authorizationService = new ApplicationAuthorizationService(identityRepository);
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", config.trustProxy ? 1 : false);
  app.use(express.json({ limit: "16kb", strict: true }));
  // Install request-scoped sessions on the main application before mounting SSO routes.
  app.use(session({
    name: config.sessionCookieName, secret: config.sessionSecret, store: sessionStore,
    resave: false, saveUninitialized: false, rolling: true, unset: "destroy",
    cookie: {
      path: "/", httpOnly: true, secure: config.sessionCookieSecure,
      sameSite: config.sessionCookieSameSite, domain: config.sessionCookieDomain,
      maxAge: config.sessionIdleSeconds * 1000
    }
  }));
  app.get("/healthz", (_request, response) => response.status(200).json({ status: "alive" }));
  app.get("/readyz", async (_request, response) => {
    try {
      await readinessCheck();
      return response.status(200).json({ status: "ready" });
    } catch {
      return response.status(503).json({ status: "not_ready" });
    }
  });
  app.use(createSsoRouter({ config, orchestrator, authorizationService, protectedResourceHandler }));
  app.use((error, _request, response, _next) => {
    const status = Number.isInteger(error && error.statusCode) ? error.statusCode : 503;
    const publicCode = status >= 500 ? "service_unavailable" : (error.code || "request_rejected");
    response.status(status).json({ error: publicCode });
  });
  return app;
}
