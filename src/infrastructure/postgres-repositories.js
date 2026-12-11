import { randomUUID } from "node:crypto";
import { InvalidIdentityError } from "../errors.js";
export class PostgresIdentityRepository {
  constructor(pool) { this.pool = pool; }
  async resolveIdentity({ organizationId, tenantId, profileId }) {
    const result = await this.pool.query(
      "SELECT local_user_id, tenant_id FROM sso_identity_links WHERE provider = $1 AND organization_id = $2 AND external_profile_id = $3 AND active = TRUE",
      ["workos-sso", organizationId, profileId]
    );
    if (result.rows.length === 0) {
      // Record the unlinked external identifier for controlled admin review; do not provision an account.
      await this.pool.query(
        "INSERT INTO pending_sso_identity_links (provider, organization_id, external_profile_id, expected_tenant_id) VALUES ($1,$2,$3,$4) ON CONFLICT (provider, organization_id, external_profile_id) DO UPDATE SET last_seen_at = NOW(), seen_count = pending_sso_identity_links.seen_count + 1",
        ["workos-sso", organizationId, profileId, tenantId]
      );
      throw new InvalidIdentityError();
    }
    if (result.rows.length !== 1 || result.rows[0].tenant_id !== tenantId) throw new InvalidIdentityError();
    return { userId: result.rows[0].local_user_id, tenantId: result.rows[0].tenant_id };
  }
  async isAuthorized({ userId, tenantId, resource, operation }) {
    const result = await this.pool.query(
      "SELECT 1 FROM application_permissions WHERE tenant_id = $1 AND local_user_id = $2 AND resource = $3 AND operation = $4 AND enabled = TRUE LIMIT 1",
      [tenantId, userId, resource, operation]
    );
    return result.rowCount === 1;
  }
}
export class PostgresAuditSink {
  constructor(pool) { this.pool = pool; }
  async write(event) {
    await this.pool.query(
      "INSERT INTO security_audit_events (trace_id, event_type, outcome, transaction_id, provider_key, organization_id, tenant_id, local_user_id, operation, metadata) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb)",
      [
        event.traceId || randomUUID(), event.eventType, event.outcome,
        event.transactionId || null, event.providerKey || null, event.organizationId || null,
        event.tenantId || null, event.userId || null, event.operation || null,
        JSON.stringify(event.metadata || {})
      ]
    );
  }
}
