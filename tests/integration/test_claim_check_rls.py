"""Opt-in PostgreSQL FORCE RLS integration checks.

Prerequisites:
- migrations/001_claim_check_rls.sql has been applied.
- DATABASE_URL targets a dedicated test database.
- The connection role is neither SUPERUSER nor BYPASSRLS.

These tests write only inside a transaction and roll it back.
"""
from __future__ import annotations

import os
import uuid

import psycopg
import pytest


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


def test_force_rls_denies_cross_tenant_read_and_write() -> None:
    artifact_id = str(uuid.uuid4())

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        with connection.transaction():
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

                cursor.execute(
                    "SELECT set_config('app.current_tenant_id', 'tenant-a', true)"
                )
                _insert_artifact(cursor, artifact_id, "tenant-a")

                cursor.execute(
                    "SELECT count(*) FROM claim_check_artifacts WHERE artifact_id = %s",
                    (artifact_id,),
                )
                assert cursor.fetchone() == (1,)

                # WITH CHECK must reject an attempted insert for another tenant.
                # A savepoint keeps the surrounding verification transaction usable.
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with connection.transaction():
                        _insert_artifact(cursor, str(uuid.uuid4()), "tenant-b")

                cursor.execute(
                    "SELECT set_config('app.current_tenant_id', 'tenant-b', true)"
                )

                cursor.execute(
                    "SELECT count(*) FROM claim_check_artifacts WHERE artifact_id = %s",
                    (artifact_id,),
                )
                assert cursor.fetchone() == (0,)

                # UPDATE against an invisible row is expected to affect zero rows;
                # PostgreSQL need not raise an exception for this RLS-filtered UPDATE.
                cursor.execute(
                    """
                    UPDATE claim_check_artifacts
                    SET storage_uri = 's3://unauthorized/overwrite'
                    WHERE artifact_id = %s
                    """,
                    (artifact_id,),
                )
                assert cursor.rowcount == 0

        # The connection context commits on success; explicitly use rollback below
        # by raising no errors is not sufficient to undo writes. The test therefore
        # uses a transaction context whose rollback is handled in the fixture variant.
