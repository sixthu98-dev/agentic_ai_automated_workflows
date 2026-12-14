"""PostgreSQL integration tests for the immutable EvidenceStore staging backend."""
from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from src.aras_evidence.contracts import (
    EvidenceRegistration,
    EvidenceStatus,
    EvidenceVerificationEvent,
)
from src.aras_evidence.postgres import EvidenceConflictError, PostgresEvidenceStore


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("ARAS_EVIDENCE_DATABASE_URL"),
        reason="ARAS_EVIDENCE_DATABASE_URL is required for EvidenceStore integration tests",
    ),
]


def _registration(tenant: str, artifact_id: str, content: bytes) -> EvidenceRegistration:
    now = datetime.now(timezone.utc)
    return EvidenceRegistration(
        tenant_id=tenant,
        source_system="integration-test",
        source_artifact_id=artifact_id,
        source_run_id="run-integration",
        source_revision="b" * 40,
        content_type="application/zip",
        content=content,
        collected_at=now,
        retention_expires_at=now + timedelta(days=2),
        reported_sha256=hashlib.sha256(content).hexdigest(),
    )


@pytest.fixture
def store():
    tenant = os.environ.get("ARAS_EVIDENCE_TENANT_ID", "aras-evidence-ci")
    return PostgresEvidenceStore(os.environ["ARAS_EVIDENCE_DATABASE_URL"], tenant)


def test_round_trip_idempotency_and_append_only_verification(store):
    content = b"preserve exact original artifact bytes\x00\xff"
    registration = _registration(store._tenant_id, f"artifact-{uuid.uuid4()}", content)

    import asyncio
    record = asyncio.run(store.register(registration))
    assert record.status is EvidenceStatus.PENDING
    assert asyncio.run(store.read_content(store._tenant_id, record.evidence_id)) == content

    duplicate = asyncio.run(store.register(registration))
    assert duplicate.evidence_id == record.evidence_id
    assert duplicate.sha256 == hashlib.sha256(content).hexdigest()

    event = EvidenceVerificationEvent(
        verification_id=str(uuid.uuid4()),
        evidence_id=record.evidence_id,
        tenant_id=store._tenant_id,
        status=EvidenceStatus.VERIFIED,
        verifier="independent-sha256",
        verified_at=datetime.now(timezone.utc),
        computed_sha256=hashlib.sha256(content).hexdigest(),
        reported_sha256=registration.reported_sha256,
    )
    asyncio.run(store.append_verification(event))
    assert asyncio.run(store.get(store._tenant_id, record.evidence_id)).status is EvidenceStatus.VERIFIED
    assert len(asyncio.run(store.list_verifications(store._tenant_id, record.evidence_id))) == 1

    with pytest.raises(EvidenceConflictError):
        asyncio.run(store.register(_registration(
            store._tenant_id, registration.source_artifact_id, b"different bytes"
        )))


def test_tenant_scoping_and_database_immutable_triggers(store):
    content = b"tenant isolation evidence"
    registration = _registration(store._tenant_id, f"tenant-{uuid.uuid4()}", content)
    import asyncio
    record = asyncio.run(store.register(registration))

    assert asyncio.run(store.get("another-tenant", record.evidence_id)) is None
    with pytest.raises(Exception):
        asyncio.run(store.read_content("another-tenant", record.evidence_id))

    with psycopg.connect(os.environ["ARAS_EVIDENCE_DATABASE_URL"]) as connection:
        connection.execute(
            "SELECT set_config('app.current_tenant_id', %s, false)",
            ("another-tenant",),
        )
        invisible = connection.execute(
            "SELECT count(*) FROM aras_evidence_records WHERE evidence_id=%s",
            (record.evidence_id,),
        ).fetchone()
        assert invisible == (0,)

        connection.execute(
            "SELECT set_config('app.current_tenant_id', %s, false)",
            (store._tenant_id,),
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE aras_evidence_records SET content = %s WHERE evidence_id = %s",
                (b"mutated", record.evidence_id),
            )
        connection.rollback()


def test_database_role_is_subject_to_force_rls(store):
    with psycopg.connect(os.environ["ARAS_EVIDENCE_DATABASE_URL"]) as connection:
        row = connection.execute(
            """SELECT role.rolsuper, role.rolbypassrls,
                      records.relrowsecurity, records.relforcerowsecurity,
                      events.relrowsecurity, events.relforcerowsecurity
               FROM pg_roles role
               CROSS JOIN pg_class records
               CROSS JOIN pg_class events
               WHERE role.rolname=current_user
                 AND records.oid='aras_evidence_records'::regclass
                 AND events.oid='aras_evidence_verification_events'::regclass"""
        ).fetchone()
    assert row == (False, False, True, True, True, True)
