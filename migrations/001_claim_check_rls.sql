-- Migration: 001_claim_check_rls.sql
-- Requirements: AR-009 (State Update and Persistence), AR-010 (Audit & Evidence Repository)
-- Security invariant: every row is visible and writable only in its tenant context.
-- Apply using a migration/owner role. Runtime access must use a dedicated non-superuser,
-- non-BYPASSRLS role. FORCE ROW LEVEL SECURITY also subjects the table owner to policies.

BEGIN;

CREATE TABLE IF NOT EXISTS claim_check_artifacts (
    artifact_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    storage_uri TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'application/json',
    byte_size BIGINT NOT NULL CHECK (byte_size >= 0),
    canonical_sha256 CHAR(64) NOT NULL CHECK (canonical_sha256 ~ '^[a-fA-F0-9]{64}$'),
    hmac_signature CHAR(64) NOT NULL CHECK (hmac_signature ~ '^[a-fA-F0-9]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retention_expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_claim_check_artifacts_tenant_id
    ON claim_check_artifacts (tenant_id);

ALTER TABLE claim_check_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE claim_check_artifacts FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation_policy ON claim_check_artifacts;

CREATE POLICY tenant_isolation_policy ON claim_check_artifacts
    FOR ALL
    USING (tenant_id = current_setting('app.current_tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));

COMMIT;
