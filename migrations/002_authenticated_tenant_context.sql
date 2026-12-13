-- Migration: 002_authenticated_tenant_context.sql
-- Requires 001_claim_check_rls.sql and pgcrypto.
-- The key table is owned by the migration/owner role. The runtime role must not
-- receive SELECT/INSERT/UPDATE/DELETE privileges on private.tenant_context_keys.
-- A separate trusted connection broker provisions key material and signs context.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS private;
REVOKE ALL ON SCHEMA private FROM PUBLIC;

CREATE TABLE IF NOT EXISTS private.tenant_context_keys (
    key_id TEXT PRIMARY KEY,
    key_material BYTEA NOT NULL CHECK (octet_length(key_material) >= 32),
    active BOOLEAN NOT NULL DEFAULT FALSE
);

REVOKE ALL ON TABLE private.tenant_context_keys FROM PUBLIC;

CREATE OR REPLACE FUNCTION public.current_authenticated_tenant_id()
RETURNS TEXT
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$
DECLARE
    context_tenant TEXT;
    context_principal TEXT;
    context_issued_at TEXT;
    context_nonce TEXT;
    context_key_id TEXT;
    context_signature TEXT;
    signing_key BYTEA;
    expected_signature BYTEA;
    issued_at_epoch BIGINT;
    signed_payload TEXT;
BEGIN
    context_tenant := current_setting('app.current_tenant_id', true);
    context_principal := current_setting('app.current_principal_id', true);
    context_issued_at := current_setting('app.tenant_context_issued_at', true);
    context_nonce := current_setting('app.tenant_context_nonce', true);
    context_key_id := current_setting('app.tenant_context_key_id', true);
    context_signature := current_setting('app.tenant_context_signature', true);

    IF context_tenant IS NULL OR context_tenant = ''
       OR context_principal IS NULL OR context_principal = ''
       OR context_issued_at IS NULL OR context_nonce IS NULL
       OR context_key_id IS NULL OR context_signature IS NULL THEN
        RETURN NULL;
    END IF;

    IF context_issued_at !~ '^[0-9]{1,12}$'
       OR context_nonce !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'
       OR context_signature !~* '^[0-9a-f]{64}$' THEN
        RETURN NULL;
    END IF;

    issued_at_epoch := context_issued_at::BIGINT;
    IF abs(extract(epoch FROM clock_timestamp())::BIGINT - issued_at_epoch) > 60 THEN
        RETURN NULL;
    END IF;

    SELECT key_material INTO signing_key
    FROM private.tenant_context_keys
    WHERE key_id = context_key_id AND active = TRUE;

    IF signing_key IS NULL THEN
        RETURN NULL;
    END IF;

    signed_payload := jsonb_build_object(
        'issued_at', issued_at_epoch,
        'key_id', context_key_id,
        'nonce', context_nonce,
        'principal_id', context_principal,
        'tenant_id', context_tenant,
        'version', 1
    )::TEXT;

    expected_signature := public.hmac(
        convert_to(signed_payload, 'UTF8'), signing_key, 'sha256'
    );

    IF expected_signature <> decode(context_signature, 'hex') THEN
        RETURN NULL;
    END IF;

    RETURN context_tenant;
EXCEPTION WHEN OTHERS THEN
    -- Invalid/malformed context must never broaden row visibility.
    RETURN NULL;
END;
$function$;

REVOKE ALL ON FUNCTION public.current_authenticated_tenant_id() FROM PUBLIC;

DROP POLICY IF EXISTS tenant_isolation_policy ON claim_check_artifacts;
CREATE POLICY tenant_isolation_policy ON claim_check_artifacts
    FOR ALL
    USING (tenant_id = public.current_authenticated_tenant_id())
    WITH CHECK (tenant_id = public.current_authenticated_tenant_id());

ALTER TABLE claim_check_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE claim_check_artifacts FORCE ROW LEVEL SECURITY;

COMMIT;
