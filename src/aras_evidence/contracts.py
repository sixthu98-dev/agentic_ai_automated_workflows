"""Provider-neutral contracts for immutable ARAS evidence.

The contract is intentionally independent from runtime-framework adapters and
persistence vendors. Implementations own durable bytes and append-only records;
a database may persist metadata but is not itself the evidence object.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Mapping, Protocol, Sequence


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class EvidenceStatus(StrEnum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    MISMATCH = "MISMATCH"
    REJECTED = "REJECTED"


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _require_utc_datetime(name: str, value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")
    if value.utcoffset() != timezone.utc.utcoffset(value):
        raise ValueError(f"{name} must be expressed in UTC")


def _require_sha256(name: str, value: str | None) -> None:
    if value is not None and not _SHA256_RE.fullmatch(value):
        raise ValueError(f"{name} must be a lowercase SHA-256 hex digest")


@dataclass(frozen=True, slots=True)
class EvidenceRegistration:
    """Input to immutable registration; content is the original byte stream."""

    tenant_id: str
    source_system: str
    source_artifact_id: str
    source_run_id: str
    source_revision: str
    content_type: str
    content: bytes
    collected_at: datetime
    retention_expires_at: datetime | None = None
    reported_sha256: str | None = None
    trace_id: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "tenant_id", "source_system", "source_artifact_id",
            "source_run_id", "source_revision", "content_type",
        ):
            _require_text(name, getattr(self, name))
        if not isinstance(self.content, bytes):
            raise TypeError("content must be the original bytes")
        _require_utc_datetime("collected_at", self.collected_at)
        if self.retention_expires_at is not None:
            _require_utc_datetime("retention_expires_at", self.retention_expires_at)
            if self.retention_expires_at <= self.collected_at:
                raise ValueError("retention_expires_at must be later than collected_at")
        _require_sha256("reported_sha256", self.reported_sha256)
        if self.trace_id is not None:
            _require_text("trace_id", self.trace_id)
        if any(not isinstance(k, str) or not isinstance(v, str)
               for k, v in self.metadata.items()):
            raise TypeError("metadata must contain string keys and values")


@dataclass(frozen=True, slots=True)
class EvidenceRecord:
    """Immutable evidence metadata; content is retrieved through EvidenceStore."""

    evidence_id: str
    tenant_id: str
    source_system: str
    source_artifact_id: str
    source_run_id: str
    source_revision: str
    content_type: str
    byte_size: int
    storage_uri: str
    sha256: str
    status: EvidenceStatus
    collected_at: datetime
    registered_at: datetime
    retention_expires_at: datetime | None = None
    reported_sha256: str | None = None
    trace_id: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "evidence_id", "tenant_id", "source_system", "source_artifact_id",
            "source_run_id", "source_revision", "content_type", "storage_uri",
        ):
            _require_text(name, getattr(self, name))
        if not isinstance(self.byte_size, int) or self.byte_size < 0:
            raise ValueError("byte_size must be a non-negative integer")
        _require_sha256("sha256", self.sha256)
        _require_sha256("reported_sha256", self.reported_sha256)
        _require_utc_datetime("collected_at", self.collected_at)
        _require_utc_datetime("registered_at", self.registered_at)
        if self.retention_expires_at is not None:
            _require_utc_datetime("retention_expires_at", self.retention_expires_at)
        if not isinstance(self.status, EvidenceStatus):
            raise TypeError("status must be an EvidenceStatus")


@dataclass(frozen=True, slots=True)
class EvidenceVerificationEvent:
    """Append-only verification outcome; re-verification creates another event."""

    verification_id: str
    evidence_id: str
    tenant_id: str
    status: EvidenceStatus
    verifier: str
    verified_at: datetime
    computed_sha256: str
    reported_sha256: str | None = None
    reason: str | None = None
    trace_id: str | None = None

    def __post_init__(self) -> None:
        for name in ("verification_id", "evidence_id", "tenant_id", "verifier"):
            _require_text(name, getattr(self, name))
        _require_utc_datetime("verified_at", self.verified_at)
        _require_sha256("computed_sha256", self.computed_sha256)
        _require_sha256("reported_sha256", self.reported_sha256)
        if self.status is EvidenceStatus.VERIFIED:
            if self.reported_sha256 is None or self.computed_sha256 != self.reported_sha256:
                raise ValueError("VERIFIED requires matching reported and computed digests")


class EvidenceStore(Protocol):
    """Tenant-scoped, immutable evidence contract.

    Implementations MUST:
    - preserve the exact bytes supplied in EvidenceRegistration.content;
    - compute SHA-256 independently over those bytes;
    - retain provenance and verification history as append-only records;
    - scope every lookup and content read by tenant_id;
    - make registration idempotent for (tenant_id, source_system,
      source_artifact_id), returning the existing record only when its digest
      matches; a different digest for that identity is a conflict;
    - never expose update or delete operations through this contract.
    """

    async def register(self, registration: EvidenceRegistration) -> EvidenceRecord: ...

    async def get(self, tenant_id: str, evidence_id: str) -> EvidenceRecord | None: ...

    async def read_content(self, tenant_id: str, evidence_id: str) -> bytes: ...

    async def append_verification(
        self, event: EvidenceVerificationEvent
    ) -> EvidenceVerificationEvent: ...

    async def list_verifications(
        self, tenant_id: str, evidence_id: str
    ) -> Sequence[EvidenceVerificationEvent]: ...
