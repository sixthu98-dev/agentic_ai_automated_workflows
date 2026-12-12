BEGIN;
CREATE TABLE IF NOT EXISTS sso_identity_links (
    provider TEXT NOT NULL,
    organization_id TEXT NOT NULL,
    external_profile_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_user_id TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (provider, organization_id, external_profile_id)
);
CREATE INDEX IF NOT EXISTS sso_identity_links_local_identity_idx
    ON sso_identity_links (tenant_id, local_user_id);
CREATE TABLE IF NOT EXISTS application_permissions (
    tenant_id TEXT NOT NULL,
    local_user_id TEXT NOT NULL,
    resource TEXT NOT NULL,
    operation TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, local_user_id, resource, operation)
);
CREATE TABLE IF NOT EXISTS security_audit_events (
    event_id BIGSERIAL PRIMARY KEY,
    trace_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    outcome TEXT NOT NULL,
    transaction_id UUID,
    provider_key TEXT,
    organization_id TEXT,
    tenant_id TEXT,
    local_user_id TEXT,
    operation TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS pending_sso_identity_links (
    provider TEXT NOT NULL,
    organization_id TEXT NOT NULL,
    external_profile_id TEXT NOT NULL,
    expected_tenant_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    seen_count BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (provider, organization_id, external_profile_id),
    CHECK (status IN ('PENDING', 'LINKED', 'REJECTED'))
);
CREATE INDEX IF NOT EXISTS pending_sso_identity_links_status_idx
    ON pending_sso_identity_links (status, last_seen_at DESC);

CREATE INDEX IF NOT EXISTS security_audit_events_created_at_idx ON security_audit_events (created_at DESC);
CREATE INDEX IF NOT EXISTS security_audit_events_trace_id_idx ON security_audit_events (trace_id);
COMMIT;
