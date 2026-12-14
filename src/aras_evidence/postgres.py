"""PostgreSQL staging implementation of the provider-neutral EvidenceStore."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Sequence

import psycopg
from psycopg.rows import dict_row

from .contracts import (
    EvidenceRecord,
    EvidenceRegistration,
    EvidenceStatus,
    EvidenceVerificationEvent,
)


class EvidenceConflictError(RuntimeError):
    """An idempotency key was reused with different content."""


class EvidenceNotFoundError(LookupError):
    """Evidence does not exist in the requested tenant."""


class PostgresEvidenceStore:
    """Tenant-scoped PostgreSQL BYTEA store for non-production staging.

    The connection role must be non-superuser, NO BYPASSRLS, and scoped to the
    configured tenant. No update/delete methods are exposed.
    """

    def __init__(self, dsn: str, tenant_id: str):
        if not dsn or not dsn.strip():
            raise ValueError("dsn must be provided")
        if not tenant_id or not tenant_id.strip():
            raise ValueError("tenant_id must be provided")
        self._dsn = dsn
        self._tenant_id = tenant_id

    def _connect(self):
        connection = psycopg.connect(self._dsn, row_factory=dict_row)
        connection.execute(
            "SELECT set_config('app.current_tenant_id', %s, false)",
            (self._tenant_id,),
        )
        return connection

    @staticmethod
    def _record(row: dict, status: EvidenceStatus | None = None) -> EvidenceRecord:
        return EvidenceRecord(
            evidence_id=str(row["evidence_id"]),
            tenant_id=row["tenant_id"],
            source_system=row["source_system"],
            source_artifact_id=row["source_artifact_id"],
            source_run_id=row["source_run_id"],
            source_revision=row["source_revision"],
            content_type=row["content_type"],
            byte_size=row["byte_size"],
            storage_uri=row["storage_uri"],
            sha256=row["sha256"].strip(),
            status=status or EvidenceStatus(row["status"]),
            collected_at=row["collected_at"],
            registered_at=row["registered_at"],
            retention_expires_at=row["retention_expires_at"],
            reported_sha256=row["reported_sha256"].strip() if row["reported_sha256"] else None,
            trace_id=row["trace_id"],
            metadata=row["metadata"] or {},
        )

    async def register(self, registration: EvidenceRegistration) -> EvidenceRecord:
        if registration.tenant_id != self._tenant_id:
            raise PermissionError("registration tenant does not match configured tenant")
        computed = hashlib.sha256(registration.content).hexdigest()
        evidence_id = uuid.uuid4()
        storage_uri = f"postgresql://{self._tenant_id}/aras-evidence/{evidence_id}"
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO aras_evidence_records (
                        evidence_id, tenant_id, source_system, source_artifact_id,
                        source_run_id, source_revision, content_type, byte_size,
                        storage_uri, sha256, reported_sha256, status, content,
                        collected_at, retention_expires_at, trace_id, metadata
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s,%s,%s,%s,%s)
                    ON CONFLICT (tenant_id, source_system, source_artifact_id) DO NOTHING""",
                    (
                        evidence_id, registration.tenant_id, registration.source_system,
                        registration.source_artifact_id, registration.source_run_id,
                        registration.source_revision, registration.content_type,
                        len(registration.content), storage_uri, computed,
                        registration.reported_sha256, registration.content,
                        registration.collected_at, registration.retention_expires_at,
                        registration.trace_id, json.dumps(dict(registration.metadata)),
                    ),
                )
                cursor.execute(
                    """SELECT * FROM aras_evidence_records
                       WHERE tenant_id=%s AND source_system=%s AND source_artifact_id=%s""",
                    (self._tenant_id, registration.source_system, registration.source_artifact_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("evidence insert could not be resolved")
                if row["sha256"].strip() != computed:
                    raise EvidenceConflictError("source artifact identity already exists with different bytes")
                cursor.execute(
                    """SELECT status FROM aras_evidence_verification_events
                       WHERE tenant_id=%s AND evidence_id=%s
                       ORDER BY verified_at DESC, verification_id DESC LIMIT 1""",
                    (self._tenant_id, str(row["evidence_id"])),
                )
                latest = cursor.fetchone()
                return self._record(
                    row, EvidenceStatus(latest["status"]) if latest else None
                )

    async def get(self, tenant_id: str, evidence_id: str) -> EvidenceRecord | None:
        if tenant_id != self._tenant_id:
            return None
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM aras_evidence_records WHERE tenant_id=%s AND evidence_id=%s",
                    (tenant_id, evidence_id),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                cursor.execute(
                    """SELECT status FROM aras_evidence_verification_events
                       WHERE tenant_id=%s AND evidence_id=%s
                       ORDER BY verified_at DESC, verification_id DESC LIMIT 1""",
                    (tenant_id, evidence_id),
                )
                latest = cursor.fetchone()
                return self._record(row, EvidenceStatus(latest["status"]) if latest else None)

    async def read_content(self, tenant_id: str, evidence_id: str) -> bytes:
        if tenant_id != self._tenant_id:
            raise EvidenceNotFoundError("evidence not found")
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT content FROM aras_evidence_records WHERE tenant_id=%s AND evidence_id=%s",
                    (tenant_id, evidence_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise EvidenceNotFoundError("evidence not found")
                return bytes(row["content"])

    async def append_verification(
        self, event: EvidenceVerificationEvent
    ) -> EvidenceVerificationEvent:
        if event.tenant_id != self._tenant_id:
            raise PermissionError("verification tenant does not match configured tenant")
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT sha256, reported_sha256 FROM aras_evidence_records
                       WHERE tenant_id=%s AND evidence_id=%s""",
                    (event.tenant_id, event.evidence_id),
                )
                record = cursor.fetchone()
                if record is None:
                    raise EvidenceNotFoundError("evidence not found")
                if (
                    event.status is EvidenceStatus.VERIFIED
                    and event.computed_sha256 != record["sha256"].strip()
                ):
                    raise ValueError("VERIFIED digest does not match registered content digest")
                if event.reported_sha256 != (
                    record["reported_sha256"].strip() if record["reported_sha256"] else None
                ):
                    raise ValueError("verification reported digest differs from registration provenance")
                cursor.execute(
                    """INSERT INTO aras_evidence_verification_events (
                        verification_id,evidence_id,tenant_id,status,verifier,
                        verified_at,computed_sha256,reported_sha256,reason,trace_id
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        event.verification_id, event.evidence_id, event.tenant_id,
                        event.status.value, event.verifier, event.verified_at,
                        event.computed_sha256, event.reported_sha256, event.reason,
                        event.trace_id,
                    ),
                )
        return event

    async def list_verifications(
        self, tenant_id: str, evidence_id: str
    ) -> Sequence[EvidenceVerificationEvent]:
        if tenant_id != self._tenant_id:
            return []
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT * FROM aras_evidence_verification_events
                       WHERE tenant_id=%s AND evidence_id=%s
                       ORDER BY verified_at, verification_id""",
                    (tenant_id, evidence_id),
                )
                return [
                    EvidenceVerificationEvent(
                        verification_id=str(row["verification_id"]),
                        evidence_id=str(row["evidence_id"]),
                        tenant_id=row["tenant_id"],
                        status=EvidenceStatus(row["status"]),
                        verifier=row["verifier"],
                        verified_at=row["verified_at"],
                        computed_sha256=row["computed_sha256"].strip(),
                        reported_sha256=row["reported_sha256"].strip() if row["reported_sha256"] else None,
                        reason=row["reason"],
                        trace_id=row["trace_id"],
                    )
                    for row in cursor.fetchall()
                ]
