"""Opt-in PostgreSQL FORCE RLS integration checks.

Prerequisites:
- migrations/001_claim_check_rls.sql has been applied.
- DATABASE_URL targets a dedicated test database.
- The connection role is neither SUPERUSER nor BYPASSRLS.

All fixture writes are rolled back before the connection is closed.
"""
from __future__ import annotations

import os
import uuid
import time

import psycopg
import pytest

from integrations.security.tenant_context import sign_tenant_context


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("DATABASE_URL"),
        reason="DATABASE_URL is required for PostgreSQL integration tests",
    ),
]


def _insert_artifact(cursor: psycopg.Cursor, artifact_id: str, tenant_id: str) -> None:
    cursor.execute(
        """
        INSERT INTO claim_check_artifacts (
            artifact_id, tenant_id, storage_uri, content_type, byte_size,
            canonical_sha256, hmac_signature, retention_expires_at
        )
        VALUES (
            %s, %s, %s, 'application/json', 0,
            repeat('a', 64), repeat('b', 64), now() + interval '1 hour'
        )
        """,
        (
            artifact_id,
            tenant_id,
            f"s3://test-bucket/tenants/{tenant_id}/{artifact_id}.jcs.json",
        ),
    )


def _set_signed_context(cursor: psycopg.Cursor, tenant_id: str) -> None:
    key = bytes.fromhex(os.environ["TENANT_CONTEXT_SIGNING_KEY_HEX"])
    context = sign_tenant_context(
        tenant_id=tenant_id,
        principal_id="ci-principal-" + tenant_id,
        key_id=os.environ["TENANT_CONTEXT_KEY_ID"],
        signing_key=key,
        issued_at=int(time.time()),
    )
    cursor.execute(
        """
        SELECT
            set_config('app.current_tenant_id', %s, true),
            set_config('app.current_principal_id', %s, true),
            set_config('app.tenant_context_issued_at', %s, true),
            set_config('app.tenant_context_nonce', %s, true),
            set_config('app.tenant_context_key_id', %s, true),
            set_config('app.tenant_context_signature', %s, true)
        """,
        (
            context.tenant_id, context.principal_id, str(context.issued_at),
            context.nonce, context.key_id, context.signature_hex,
        ),
    )


def _set_forged_context(cursor: psycopg.Cursor, tenant_id: str) -> None:
    """Simulate a runtime credential setting every GUC without the HMAC key."""
    cursor.execute(
        """
        SELECT
            set_config('app.current_tenant_id', %s, true),
            set_config('app.current_principal_id', %s, true),
            set_config('app.tenant_context_issued_at', %s, true),
            set_config('app.tenant_context_nonce', %s, true),
            set_config('app.tenant_context_key_id', %s, true),
            set_config('app.tenant_context_signature', %s, true)
        """,
        (
            tenant_id, "attacker-controlled-principal", str(int(time.time())),
            str(uuid.uuid4()), os.environ["TENANT_CONTEXT_KEY_ID"], "0" * 64,
        ),
    )


def test_force_rls_denies_cross_tenant_read_and_write() -> None:
    artifact_id = str(uuid.uuid4())

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT role.rolsuper, role.rolbypassrls,
                           cls.relrowsecurity, cls.relforcerowsecurity
                    FROM pg_roles AS role
                    CROSS JOIN pg_class AS cls
                    WHERE role.rolname = current_user
                      AND cls.oid = 'claim_check_artifacts'::regclass
                    """
                )
                assert cursor.fetchone() == (False, False, True, True)

                # Missing trusted context must expose no tenant rows.
                cursor.execute(
                    "SELECT set_config('app.current_tenant_id', %s, true)",
                    ("tenant-a",),
                )
                cursor.execute("SELECT count(*) FROM claim_check_artifacts")
                assert cursor.fetchone() == (0,)

                _set_forged_context(cursor, "tenant-a")
                cursor.execute("SELECT count(*) FROM claim_check_artifacts")
                assert cursor.fetchone() == (0,)

                _set_signed_context(cursor, "tenant-a")
                _insert_artifact(cursor, artifact_id, "tenant-a")

                cursor.execute(
                    "SELECT count(*) FROM claim_check_artifacts WHERE artifact_id = %s",
                    (artifact_id,),
                )
                assert cursor.fetchone() == (1,)

                # WITH CHECK must reject an attempted insert for another tenant.
                # The nested transaction is a savepoint, preserving the outer test.
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with connection.transaction():
                        _insert_artifact(cursor, str(uuid.uuid4()), "tenant-b")

                # Adversarial tenant switch: change only the tenant GUC while
                # retaining tenant-a's signature. The signed context must fail closed.
                cursor.execute(
                    "SELECT set_config('app.current_tenant_id', %s, true)",
                    ("tenant-b",),
                )
                cursor.execute(
                    "SELECT count(*) FROM claim_check_artifacts WHERE artifact_id = %s",
                    (artifact_id,),
                )
                assert cursor.fetchone() == (0,)

                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with connection.transaction():
                        _insert_artifact(cursor, str(uuid.uuid4()), "tenant-b")

                # A complete broker-signed tenant-b context is valid, but sees no
                # tenant-a rows. The runtime role cannot read the signing key table.
                _set_signed_context(cursor, "tenant-b")
                cursor.execute(
                    "SELECT count(*) FROM claim_check_artifacts WHERE artifact_id = %s",
                    (artifact_id,),
                )
                assert cursor.fetchone() == (0,)
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with connection.transaction():
                        cursor.execute("SELECT key_material FROM private.tenant_context_keys")

                # RLS filters the invisible row; UPDATE normally affects zero rows.
                cursor.execute(
                    """
                    UPDATE claim_check_artifacts
                    SET storage_uri = 's3://unauthorized/overwrite'
                    WHERE artifact_id = %s
                    """,
                    (artifact_id,),
                )
                assert cursor.rowcount == 0
        finally:
            # The connection context manager commits successful transactions.
            # Roll back explicitly so this integration check leaves no fixture rows.
            connection.rollback()
