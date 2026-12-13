from __future__ import annotations

import asyncio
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


def make_identity(audience: str = "trusted-broker") -> PeerIdentity:
    return PeerIdentity(
        issuer="https://issuer.example.test",
        subject="spiffe://example.test/ns/runtime/sa/broker-client",
        audience=audience,
        identity_uri="spiffe://example.test/ns/runtime/sa/broker-client",
        trust_domain="example.test",
        not_before=NOW,
        expires_at=NOW + timedelta(minutes=5),
        certificate_fingerprint="sha256:abc",
    )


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


def test_secret_metadata_requires_timezone_aware_timestamps():
    naive = datetime(2026, 12, 13)
    with pytest.raises(ValueError, match="timezone-aware"):
        SecretMetadata("broker-key", "v1", created_at=naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        SecretMetadata("broker-key", "v1", expires_at=naive)


def test_secret_metadata_labels_are_copied_and_immutable():
    source = {"environment": "test"}
    metadata = SecretMetadata("broker-key", "v1", labels=source)
    source["environment"] = "production"
    assert metadata.labels["environment"] == "test"
    with pytest.raises(TypeError):
        metadata.labels["environment"] = "production"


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


def test_identity_evidence_requires_certificate_chain_and_aware_timestamp():
    with pytest.raises(ValueError):
        IdentityEvidence((), NOW)
    with pytest.raises(ValueError, match="timezone-aware"):
        IdentityEvidence((b"certificate",), datetime(2026, 12, 13))


def test_peer_identity_requires_validity_window_and_identity_fields():
    assert make_identity().audience == "trusted-broker"
    with pytest.raises(ValueError):
        PeerIdentity(
            issuer="", subject="s", audience="a", identity_uri="u",
            trust_domain="d", not_before=NOW, expires_at=NOW,
            certificate_fingerprint="fp",
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        PeerIdentity(
            issuer="issuer", subject="subject", audience="audience",
            identity_uri="identity", trust_domain="domain",
            not_before=datetime(2026, 12, 13),
            expires_at=NOW + timedelta(minutes=5),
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
    assert retired.retired_versions == frozenset({"v1"})


def test_rotation_rejects_staging_duplicate_or_concurrent_rotation():
    initial = RotationSnapshot(active_version="v1")
    with pytest.raises(ValueError):
        initial.stage("v1")
    with pytest.raises(ValueError):
        initial.stage(" ")
    with pytest.raises(ValueError):
        initial.stage("v2").stage("v3")


def test_rotation_rejects_restage_of_overlap_and_retired_versions():
    active_overlap = (
        RotationSnapshot(active_version="v1")
        .stage("v2")
        .begin_overlap()
        .activate_staged()
    )
    with pytest.raises(ValueError, match="previously used"):
        active_overlap.stage("v1")

    retired = active_overlap.retire("v1")
    with pytest.raises(ValueError, match="previously used"):
        retired.stage("v1")

    next_rotation = retired.stage("v3").begin_overlap()
    assert next_rotation.overlap_versions == ("v2", "v3")


def test_rotation_rejects_inconsistent_overlap_snapshots():
    with pytest.raises(ValueError, match="represented"):
        RotationSnapshot(active_version="v1", overlap_versions=("v2",))
    with pytest.raises(ValueError, match="retired or revoked"):
        RotationSnapshot(
            active_version="v1",
            overlap_versions=("v1", "v2"),
            retired_versions=frozenset({"v2"}),
        )
    with pytest.raises(ValueError, match="must differ"):
        RotationSnapshot(active_version="v1", staged_version="v1")


def test_rotation_does_not_start_new_overlap_before_old_overlap_is_retired():
    state = (
        RotationSnapshot(active_version="v1")
        .stage("v2")
        .begin_overlap()
        .activate_staged()
    )
    with pytest.raises(ValueError, match="retire prior overlap"):
        state.stage("v3")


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
            return SecretMaterial(
                b"test-only", SecretMetadata(ref.name, "test-v1")
            )

        async def get_metadata(self, ref):
            return SecretMetadata(ref.name, "test-v1")

    class FakeVerifier:
        async def verify_peer(self, evidence, expected_audience):
            identity = make_identity(expected_audience)
            if identity.audience != expected_audience:
                raise ValueError("audience mismatch")
            return identity

    class FakeAuthorizer:
        async def authorize(self, identity, action, resource):
            return (
                identity.audience == "trusted-broker"
                and action == "secret:read"
                and resource == "broker/signing-key"
            )

    provider = FakeProvider()
    verifier = FakeVerifier()
    authorizer = FakeAuthorizer()
    assert isinstance(provider, SecretProvider)
    assert isinstance(verifier, WorkloadIdentityVerifier)
    assert isinstance(authorizer, WorkloadAuthorizer)

    async def exercise_contracts():
        ref = SecretRef("broker/signing-key")
        material = await provider.get_secret(ref)
        metadata = await provider.get_metadata(ref)
        assert isinstance(material, SecretMaterial)
        assert isinstance(metadata, SecretMetadata)

        evidence = IdentityEvidence((b"certificate",), NOW)
        identity = await verifier.verify_peer(evidence, "trusted-broker")
        assert isinstance(identity, PeerIdentity)
        assert identity.audience == "trusted-broker"
        with pytest.raises(ValueError, match="audience mismatch"):
            await verifier.verify_peer(evidence, "unexpected-audience")

        assert await authorizer.authorize(
            identity, "secret:read", "broker/signing-key"
        ) is True
        assert await authorizer.authorize(
            identity, "secret:delete", "broker/signing-key"
        ) is False
        assert await authorizer.authorize(
            identity, "secret:read", "other/resource"
        ) is False

    asyncio.run(exercise_contracts())
