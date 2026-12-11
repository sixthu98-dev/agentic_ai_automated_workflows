"""Runtime component acceptance tests for the existing Gate 1 credential boundary.

These tests execute the real GitHubCredentialProvider/GitHubCredentialPolicy
against deterministic fakes. They do not claim live GitHub Enterprise identity,
PAT policy, approval, or production Gateway enforcement.
"""
from datetime import datetime, timedelta, timezone

import pytest

from integrations.github.credential_provider import (
    CredentialEvidence,
    CredentialRequest,
    EphemeralInstallationToken,
    GitHubCredentialPolicy,
    GitHubCredentialProvider,
    InstallationTokenCache,
)
from integrations.github.endpoint_validator import (
    GitHubEndpointContract,
    GitHubEndpointRegistry,
)
from integrations.secrets.linux_secret_service import CredentialMetadata


OWNER = "sixthu98-dev"
REPOSITORY = "sixthu98-dev/agentic_ai_automated_workflows"


@pytest.fixture
def metadata():
    return CredentialMetadata(
        credential_id="runtime-test-credential",
        credential_type="github_pat",
        owner=OWNER,
        repository=REPOSITORY,
        purpose="runtime-acceptance-test",
    )


@pytest.fixture
def credential_request():
    return CredentialRequest(
        endpoint_id="repo.contents.read",
        actor_identity="verified-operator",
        target_owner=OWNER,
        target_repository=REPOSITORY,
        api_type="REST",
        method_or_operation="GET",
        path_or_operation=f"/repos/{REPOSITORY}/contents/README.md",
    )


@pytest.fixture
def evidence():
    return CredentialEvidence(
        verified=True,
        identity=OWNER,
        owner=OWNER,
        repository=REPOSITORY,
        permissions=frozenset({"contents:read"}),
        actor_authorized=True,
    )


@pytest.fixture
def provider():
    contract = GitHubEndpointContract(
        endpoint_id="repo.contents.read",
        api_type="REST",
        method_or_operation="GET",
        path_or_operation="/repos/{owner}/{repo}/contents/{path}",
        accepted_credential_types=frozenset({"github_pat"}),
        required_permissions=frozenset({"contents:read"}),
        resource_scope="repository",
    )
    registry = GitHubEndpointRegistry((contract,))
    return GitHubCredentialPolicy(registry)


class RecordingSecretStore:
    def __init__(self, value=b"opaque-test-secret"):
        self.value = value
        self.calls = []

    def retrieve(self, metadata):
        self.calls.append(metadata.credential_id)
        return self.value


def test_verified_matching_request_resolves_secret_once(provider, credential_request, metadata, evidence):
    store = RecordingSecretStore()
    adapter = GitHubCredentialProvider(secret_store=store, policy=provider)

    result = adapter.resolve(request=credential_request, metadata=metadata, evidence=evidence)

    assert result == b"opaque-test-secret"
    assert store.calls == [metadata.credential_id]


@pytest.mark.parametrize(
    "evidence_change,reason",
    [
        ({"verified": False}, "unverified identity"),
        ({"actor_authorized": False}, "unauthorized actor"),
        ({"permissions": frozenset()}, "insufficient permission"),
        ({"repository": "sixthu98-dev/other-repository"}, "repository mismatch"),
    ],
)
def test_denied_evidence_never_reaches_secret_store(
    provider, credential_request, metadata, evidence, evidence_change, reason
):
    values = {
        "verified": evidence.verified,
        "identity": evidence.identity,
        "owner": evidence.owner,
        "repository": evidence.repository,
        "permissions": evidence.permissions,
        "actor_authorized": evidence.actor_authorized,
    }
    values.update(evidence_change)
    from integrations.github.credential_provider import CredentialEvidence

    store = RecordingSecretStore()
    adapter = GitHubCredentialProvider(secret_store=store, policy=provider)

    with pytest.raises(PermissionError):
        adapter.resolve(
            request=credential_request,
            metadata=metadata,
            evidence=CredentialEvidence(**values),
        )

    assert store.calls == [], reason


def test_wrong_endpoint_path_never_reaches_secret_store(
    provider, credential_request, metadata, evidence
):
    from dataclasses import replace

    store = RecordingSecretStore()
    adapter = GitHubCredentialProvider(secret_store=store, policy=provider)
    tampered = replace(credential_request, path_or_operation=f"/repos/{REPOSITORY}/git/refs")

    with pytest.raises(PermissionError):
        adapter.resolve(request=tampered, metadata=metadata, evidence=evidence)

    assert store.calls == []


def test_credential_metadata_scope_mismatch_never_reaches_secret_store(
    provider, credential_request, evidence
):
    metadata = CredentialMetadata(
        credential_id="wrong-scope",
        credential_type="github_pat",
        owner=OWNER,
        repository=f"{OWNER}/different-repository",
        purpose="runtime-acceptance-test",
    )
    store = RecordingSecretStore()
    adapter = GitHubCredentialProvider(secret_store=store, policy=provider)

    with pytest.raises(PermissionError):
        adapter.resolve(request=credential_request, metadata=metadata, evidence=evidence)

    assert store.calls == []


def test_installation_token_cache_enforces_expiry_and_permission():
    now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    cache = InstallationTokenCache()
    cache.put(EphemeralInstallationToken(
        token=b"ephemeral-test-token",
        owner=OWNER,
        repository=REPOSITORY,
        permissions=frozenset({"contents:read"}),
        expires_at=now + timedelta(minutes=10),
    ))

    assert cache.get(
        owner=OWNER,
        repository=REPOSITORY,
        required_permissions=frozenset({"contents:read"}),
        now=now,
    ) == b"ephemeral-test-token"

    with pytest.raises(PermissionError, match="permissions"):
        cache.get(
            owner=OWNER,
            repository=REPOSITORY,
            required_permissions=frozenset({"contents:write"}),
            now=now,
        )

    with pytest.raises(PermissionError, match="expired"):
        cache.get(
            owner=OWNER,
            repository=REPOSITORY,
            required_permissions=frozenset(),
            now=now + timedelta(minutes=11),
        )


def test_installation_token_cache_does_not_cross_repository_scope():
    now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    cache = InstallationTokenCache()
    cache.put(EphemeralInstallationToken(
        token=b"repo-a-token",
        owner=OWNER,
        repository=REPOSITORY,
        permissions=frozenset({"contents:read"}),
        expires_at=now + timedelta(minutes=10),
    ))

    with pytest.raises(KeyError):
        cache.get(
            owner=OWNER,
            repository=f"{OWNER}/another-repository",
            required_permissions=frozenset({"contents:read"}),
            now=now,
        )
