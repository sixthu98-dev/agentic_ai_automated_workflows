from datetime import datetime, timedelta, timezone

import pytest

from src.aras_evidence.contracts import (
    EvidenceRegistration,
    EvidenceStatus,
    EvidenceVerificationEvent,
)


NOW = datetime.now(timezone.utc)


def registration(**overrides):
    values = {
        "tenant_id": "tenant-a",
        "source_system": "github-actions",
        "source_artifact_id": "artifact-123",
        "source_run_id": "run-456",
        "source_revision": "a" * 40,
        "content_type": "application/zip",
        "content": b"original artifact bytes",
        "collected_at": NOW,
        "retention_expires_at": NOW + timedelta(days=30),
        "reported_sha256": "a" * 64,
        "trace_id": "trace-123",
    }
    values.update(overrides)
    return EvidenceRegistration(**values)


def test_registration_preserves_original_bytes_and_provenance():
    item = registration()
    assert item.content == b"original artifact bytes"
    assert item.tenant_id == "tenant-a"
    assert item.source_artifact_id == "artifact-123"
    assert item.reported_sha256 == "a" * 64


def test_registration_rejects_non_bytes_content():
    with pytest.raises(TypeError, match="content must be the original bytes"):
        registration(content="not bytes")


def test_registration_rejects_malformed_reported_digest():
    with pytest.raises(ValueError, match="reported_sha256"):
        registration(reported_sha256="not-a-digest")


def test_registration_rejects_naive_collection_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        registration(collected_at=datetime(2026, 12, 15, 12, 0))


def test_registration_rejects_expiry_before_collection():
    with pytest.raises(ValueError, match="later than collected_at"):
        registration(retention_expires_at=NOW - timedelta(seconds=1))


def test_verified_event_requires_matching_digests():
    with pytest.raises(ValueError, match="VERIFIED requires matching"):
        EvidenceVerificationEvent(
            verification_id="verification-1",
            evidence_id="evidence-1",
            tenant_id="tenant-a",
            status=EvidenceStatus.VERIFIED,
            verifier="sha256-verifier",
            verified_at=NOW,
            computed_sha256="b" * 64,
            reported_sha256="a" * 64,
        )


def test_verified_event_accepts_matching_digests():
    event = EvidenceVerificationEvent(
        verification_id="verification-2",
        evidence_id="evidence-1",
        tenant_id="tenant-a",
        status=EvidenceStatus.VERIFIED,
        verifier="sha256-verifier",
        verified_at=NOW,
        computed_sha256="a" * 64,
        reported_sha256="a" * 64,
    )
    assert event.status is EvidenceStatus.VERIFIED
