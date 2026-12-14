-- ARAS P1 EvidenceStore staging schema.
-- Apply with a migration owner. Runtime role must be non-superuser and NO BYPASSRLS.
BEGIN;

CREATE TABLE IF NOT EXISTS aras_evidence_records (
    evidence_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_artifact_id TEXT NOT NULL,
    source_run_id TEXT NOT NULL,
    source_revision TEXT NOT NULL,
    content_type TEXT NOT NULL,
    byte_size BIGINT NOT NULL CHECK (byte_size >= 0),
    storage_uri TEXT NOT NULL,
    sha256 CHAR(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    reported_sha256 CHAR(64) CHECK (reported_sha256 IS NULL OR reported_sha256 ~ '^[0-9a-f]{64}$'),
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'VERIFIED', 'MISMATCH', 'REJECTED')),
    content BYTEA NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retention_expires_at TIMESTAMPTZ,
    trace_id TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (tenant_id, source_system, source_artifact_id)
);

CREATE TABLE IF NOT EXISTS aras_evidence_verification_events (
    verification_id UUID PRIMARY KEY,
    evidence_id UUID NOT NULL REFERENCES aras_evidence_records(evidence_id),
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'VERIFIED', 'MISMATCH', 'REJECTED')),
    verifier TEXT NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL,
    computed_sha256 CHAR(64) NOT NULL CHECK (computed_sha256 ~ '^[0-9a-f]{64}$'),
    reported_sha256 CHAR(64) CHECK (reported_sha256 IS NULL OR reported_sha256 ~ '^[0-9a-f]{64}$'),
    reason TEXT,
    trace_id TEXT
);

-- Bind each database login principal to exactly one tenant. The runtime role
-- cannot modify this mapping or choose its tenant by setting a session GUC.
CREATE TABLE IF NOT EXISTS aras_evidence_tenant_principals (
    db_role NAME PRIMARY KEY,
    tenant_id TEXT NOT NULL
);

CREATE OR REPLACE FUNCTION aras_evidence_current_tenant()
RETURNS TEXT
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $
    SELECT tenant_id
    FROM public.aras_evidence_tenant_principals
    WHERE db_role = session_user
$;

REVOKE ALL ON TABLE aras_evidence_tenant_principals FROM PUBLIC;
REVOKE ALL ON FUNCTION aras_evidence_current_tenant() FROM PUBLIC;

CREATE INDEX IF NOT EXISTS idx_aras_evidence_tenant
    ON aras_evidence_records (tenant_id, registered_at);
CREATE INDEX IF NOT EXISTS idx_aras_evidence_events
    ON aras_evidence_verification_events (tenant_id, evidence_id, verified_at);

ALTER TABLE aras_evidence_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE aras_evidence_records FORCE ROW LEVEL SECURITY;
ALTER TABLE aras_evidence_verification_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE aras_evidence_verification_events FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS aras_evidence_tenant_policy ON aras_evidence_records;
CREATE POLICY aras_evidence_tenant_policy ON aras_evidence_records
    USING (tenant_id = public.aras_evidence_current_tenant())
    WITH CHECK (tenant_id = public.aras_evidence_current_tenant());

DROP POLICY IF EXISTS aras_evidence_events_tenant_policy ON aras_evidence_verification_events;
CREATE POLICY aras_evidence_events_tenant_policy ON aras_evidence_verification_events
    USING (tenant_id = public.aras_evidence_current_tenant())
    WITH CHECK (tenant_id = public.aras_evidence_current_tenant());

CREATE OR REPLACE FUNCTION aras_reject_evidence_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'ARAS evidence records and verification events are append-only';
END;
$$;

DROP TRIGGER IF EXISTS aras_evidence_records_immutable ON aras_evidence_records;
CREATE TRIGGER aras_evidence_records_immutable
    BEFORE UPDATE OR DELETE ON aras_evidence_records
    FOR EACH ROW EXECUTE FUNCTION aras_reject_evidence_mutation();

DROP TRIGGER IF EXISTS aras_evidence_events_immutable ON aras_evidence_verification_events;
CREATE TRIGGER aras_evidence_events_immutable
    BEFORE UPDATE OR DELETE ON aras_evidence_verification_events
    FOR EACH ROW EXECUTE FUNCTION aras_reject_evidence_mutation();

COMMIT;
