import test from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { Pool } from "pg";
import { PostgresIdentityRepository, PostgresAuditSink } from "../src/infrastructure/postgres-repositories.js";
const databaseUrl = process.env.TEST_DATABASE_URL;
test("PostgreSQL persists tenant-scoped identity, permissions, and audit events", { skip: !databaseUrl }, async () => {
  const pool = new Pool({ connectionString: databaseUrl, max: 2 });
  const suffix = randomUUID();
  const tenantId = "tenant-ci-" + suffix; const userId = "user-ci-" + suffix;
  const organizationId = "org-ci-" + suffix; const profileId = "profile-ci-" + suffix;
  const repository = new PostgresIdentityRepository(pool); const audit = new PostgresAuditSink(pool);
  try {
    await pool.query(
      "INSERT INTO sso_identity_links (provider, organization_id, external_profile_id, tenant_id, local_user_id) VALUES ($1,$2,$3,$4,$5)",
      ["workos-sso", organizationId, profileId, tenantId, userId]
    );
    await pool.query(
      "INSERT INTO application_permissions (tenant_id, local_user_id, resource, operation, enabled) VALUES ($1,$2,$3,$4,TRUE)",
      [tenantId, userId, "orders", "read"]
    );
    assert.deepEqual(await repository.resolveIdentity({ organizationId, tenantId, profileId }), { userId, tenantId });
    assert.equal(await repository.isAuthorized({ userId, tenantId, resource: "orders", operation: "read" }), true);
    assert.equal(await repository.isAuthorized({ userId, tenantId: "different-tenant", resource: "orders", operation: "read" }), false);
    await audit.write({ eventType: "CI_AUDIT_TEST", outcome: "PASS", organizationId, tenantId, userId, metadata: { test: true } });
    const events = await pool.query(
      "SELECT event_type, outcome FROM security_audit_events WHERE tenant_id = $1 AND event_type = $2",
      [tenantId, "CI_AUDIT_TEST"]
    );
    assert.equal(events.rowCount, 1); assert.equal(events.rows[0].outcome, "PASS");
  } finally {
    await pool.query("DELETE FROM security_audit_events WHERE tenant_id = $1", [tenantId]);
    await pool.query("DELETE FROM application_permissions WHERE tenant_id = $1", [tenantId]);
    await pool.query("DELETE FROM sso_identity_links WHERE tenant_id = $1", [tenantId]);
    await pool.end();
  }
});


test("PostgreSQL records unknown external profiles as pending without auto-provisioning", { skip: !databaseUrl }, async () => {
  const pool = new Pool({ connectionString: databaseUrl, max: 2 });
  const suffix = randomUUID();
  const tenantId = "tenant-pending-" + suffix;
  const organizationId = "org-pending-" + suffix;
  const profileId = "profile-pending-" + suffix;
  const repository = new PostgresIdentityRepository(pool);
  try {
    await assert.rejects(
      repository.resolveIdentity({ organizationId, tenantId, profileId }),
      (error) => error && error.code === "IDENTITY_NOT_ALLOWED"
    );
    const pending = await pool.query(
      "SELECT status, expected_tenant_id, seen_count FROM pending_sso_identity_links WHERE provider = $1 AND organization_id = $2 AND external_profile_id = $3",
      ["workos-sso", organizationId, profileId]
    );
    assert.equal(pending.rowCount, 1);
    assert.equal(pending.rows[0].status, "PENDING");
    assert.equal(pending.rows[0].expected_tenant_id, tenantId);
    assert.equal(Number(pending.rows[0].seen_count), 1);
    const active = await pool.query(
      "SELECT 1 FROM sso_identity_links WHERE provider = $1 AND organization_id = $2 AND external_profile_id = $3",
      ["workos-sso", organizationId, profileId]
    );
    assert.equal(active.rowCount, 0);
  } finally {
    await pool.query(
      "DELETE FROM pending_sso_identity_links WHERE provider = $1 AND organization_id = $2 AND external_profile_id = $3",
      ["workos-sso", organizationId, profileId]
    );
    await pool.end();
  }
});
