from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from integrations.trusted_connection_broker.contracts import (
    IdentityEvidence,
    PeerIdentity,
    RotationSnapshot,
    SecretAccessDenied,
    SecretMaterial,
    SecretMetadata,
    SecretNotFound,
    SecretProvider,
    SecretProviderUnavailable,
    SecretRef,
    WorkloadAuthorizer,
    WorkloadIdentityVerifier,
)


NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


def test_secret_ref_is_logical_and_validates_required_name():
    assert SecretRef("broker/signing-key", "v2").version == "v2"
    with pytest.raises(ValueError):
        SecretRef(" ")


def test_secret_material_never_exposes_value_in_repr():
    material = SecretMaterial(
        value=b"do-not-log-this",
        metadata=SecretMetadata("broker-key", "v1"),
    )
    assert "do-not-log-this" not in repr(material)
    assert "broker-key" in repr(material)


def test_secret_material_rejects_empty_or_revoked_values():
    with pytest.raises(ValueError):
        SecretMaterial(b"", SecretMetadata("broker-key", "v1"))
    with pytest.raises(ValueError):
        SecretMaterial(
            b"secret",
            SecretMetadata("broker-key", "v1", revoked=True),
        )


def test_secret_metadata_rejects_non_positive_lifetime():
    with pytest.raises(ValueError):
        SecretMetadata(
            "broker-key", "v1",
            created_at=NOW,
            expires_at=NOW,
        )


def test_provider_failures_have_stable_safe_codes():
    assert SecretNotFound().code == "secret_not_found"
    assert SecretAccessDenied().code == "secret_access_denied"
    assert SecretProviderUnavailable().code == "secret_provider_unavailable"


def test_identity_evidence_hides_presented_token_from_repr():
    evidence = IdentityEvidence(
        peer_certificate_chain=(b"certificate",),
        observed_at=NOW,
        presented_identity_token="sensitive-bearer-token",
    )
    assert "sensitive-bearer-token" not in repr(evidence)


def test_identity_evidence_requires_certificate_chain():
    with pytest.raises(ValueError):
        IdentityEvidence((), NOW)


def test_peer_identity_requires_validity_window_and_identity_fields():
    identity = PeerIdentity(
        issuer="https://issuer.example.test",
        subject="spiffe://example.test/ns/runtime/sa/broker-client",
        audience="trusted-broker",
        identity_uri="spiffe://example.test/ns/runtime/sa/broker-client",
        trust_domain="example.test",
        not_before=NOW,
        expires_at=NOW + timedelta(minutes=5),
        certificate_fingerprint="sha256:abc",
    )
    assert identity.audience == "trusted-broker"
    with pytest.raises(ValueError):
        PeerIdentity(
            issuer="", subject="s", audience="a", identity_uri="u",
            trust_domain="d", not_before=NOW, expires_at=NOW,
            certificate_fingerprint="fp",
        )


def test_rotation_requires_overlap_before_activation():
    initial = RotationSnapshot(active_version="v1")
    staged = initial.stage("v2")
    with pytest.raises(ValueError):
        staged.activate_staged()

    overlap = staged.begin_overlap()
    activated = overlap.activate_staged()
    assert activated.active_version == "v2"
    assert activated.overlap_versions == ("v1", "v2")
    retired = activated.retire("v1")
    assert retired.active_version == "v2"
    assert retired.overlap_versions == ("v2",)


def test_rotation_rejects_staging_duplicate_or_concurrent_rotation():
    initial = RotationSnapshot(active_version="v1")
    with pytest.raises(ValueError):
        initial.stage("v1")
    with pytest.raises(ValueError):
        initial.stage(" ")
    with pytest.raises(ValueError):
        initial.stage("v2").stage("v3")


def test_revocation_overrides_overlap_and_disables_revoked_active_version():
    state = RotationSnapshot(active_version="v1").stage("v2").begin_overlap()
    revoked = state.revoke("v1")
    assert revoked.active_version is None
    assert revoked.staged_version == "v2"
    assert revoked.overlap_versions == ("v2",)
    assert "v1" in revoked.revoked_versions
    with pytest.raises(ValueError):
        revoked.stage("v1")


def test_revoked_staged_version_is_removed_and_cannot_be_activated():
    state = RotationSnapshot(active_version="v1").stage("v2")
    revoked = state.revoke("v2")
    assert revoked.staged_version is None
    with pytest.raises(ValueError):
        revoked.begin_overlap()


def test_revoked_version_cannot_be_reintroduced_into_snapshot():
    with pytest.raises(ValueError):
        RotationSnapshot(
            active_version="v1",
            overlap_versions=("v1", "v2"),
            revoked_versions=frozenset({"v2"}),
        )


def test_protocols_are_structural_contracts_not_provider_implementations():
    class FakeProvider:
        async def get_secret(self, ref):
            return SecretMaterial(b"test-only", SecretMetadata(ref.name, "test-v1"))

        async def get_metadata(self, ref):
            return SecretMetadata(ref.name, "test-v1")

    class FakeVerifier:
        async def verify_peer(self, evidence, expected_audience):
            raise NotImplementedError

    class FakeAuthorizer:
        async def authorize(self, identity, action, resource):
            return False

    assert isinstance(FakeProvider(), SecretProvider)
    assert isinstance(FakeVerifier(), WorkloadIdentityVerifier)
    assert isinstance(FakeAuthorizer(), WorkloadAuthorizer)
