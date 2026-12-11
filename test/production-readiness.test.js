import test from "node:test";
import assert from "node:assert/strict";
import { createHarness } from "./helpers.js";

test("PRD-001 liveness remains healthy while dependency readiness fails closed", async () => {
  const h = createHarness({ readinessError: new Error("dependency unavailable") });
  const agent = h.createAgent();
  await agent.get("/healthz").expect(200, { status: "alive" });
  await agent.get("/readyz").expect(503, { status: "not_ready" });
});

test("PRD-002 readiness reports ready only when dependency checks succeed", async () => {
  const h = createHarness();
  await h.createAgent().get("/readyz").expect(200, { status: "ready" });
});
