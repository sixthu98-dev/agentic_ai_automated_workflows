"""Component runtime tests using synthetic dependencies; not live Enterprise proof."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from integrations.github.credential_provider import (
    CredentialEvidence, CredentialRequest, EphemeralInstallationToken,
    GitHubCredentialPolicy, GitHubCredentialProvider, InstallationTokenCache,
)
from integrations.github.endpoint_validator import (
    GitHubEndpointContract, GitHubEndpointRegistry,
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
        purpose="synthetic-runtime-test",
    )


@pytest.fixture
def request():
    return CredentialRequest(
        endpoint_id="repo.contents.read",
        actor_identity="synthetic-actor",
        target_owner=OWNER,
        target_repository=REPOSITORY,
        api_type="REST",
        method_or_operation="GET",
        path_or_operation=f"/repos/{REPOSITORY}/contents/README.md",
    )


@pytest.fixture
def evidence():
    return CredentialEvidence(
        verified=True, identity=OWNER, owner=OWNER, repository=REPOSITORY,
        permissions=frozenset({"contents:read"}), actor_authorized=True,
    )


@pytest.fixture
def provider_and_store():
    registry = GitHubEndpointRegistry((GitHubEndpointContract(
        endpoint_id="repo.contents.read",
        api_type="REST",
        method_or_operation="GET",
        path_or_operation="/repos/{owner}/{repo}/contents/{path}",
        accepted_credential_types=frozenset({
            "github_pat", "github_app_installation_token"
        }),
        required_permissions=frozenset({"contents:read"}),
        resource_scope="repository",
    ),))

    class FakeSecretStore:
        def __init__(self):
            self.calls = 0

        def retrieve(self, _metadata):
            self.calls += 1
            return b"synthetic-secret-bytes"

    store = FakeSecretStore()
    provider = GitHubCredentialProvider(
        secret_store=store, policy=GitHubCredentialPolicy(registry)
    )
    return provider, store


def test_allow_resolves_only_after_exact_scope_and_permission_match(
    provider_and_store, request, metadata, evidence
):
    provider, store = provider_and_store
    assert provider.resolve(
        request=request, metadata=metadata, evidence=evidence
    ) == b"synthetic-secret-bytes"
    assert store.calls == 1


@pytest.mark.parametrize("change", [
    {"verified": False},
    {"identity": ""},
    {"actor_authorized": False},
    {"repository": "sixthu98-dev/unrelated-repository"},
    {"owner": "unrelated-owner"},
    {"permissions": frozenset()},
])
def test_denied_or_unverified_evidence_never_retrieves_secret(
    provider_and_store, request, metadata, evidence, change
):
    provider, store = provider_and_store
    values = {
        "verified": evidence.verified, "identity": evidence.identity,
        "owner": evidence.owner, "repository": evidence.repository,
        "permissions": evidence.permissions,
        "actor_authorized": evidence.actor_authorized,
    }
    values.update(change)
    changed = CredentialEvidence(**values)
    with pytest.raises(PermissionError):
        provider.resolve(request=request, metadata=metadata, evidence=changed)
    assert store.calls == 0


@pytest.mark.parametrize(("method", "path"), [
    ("DELETE", f"/repos/{REPOSITORY}/contents/README.md"),
    ("GET", "/repos/sixthu98-dev/other-repository/contents/README.md"),
    ("GET", f"/repos/{REPOSITORY}/actions/runs"),
])
def test_endpoint_mismatch_never_retrieves_secret(
    provider_and_store, request, metadata, evidence, method, path
):
    provider, store = provider_and_store
    changed = CredentialRequest(
        endpoint_id=request.endpoint_id, actor_identity=request.actor_identity,
        target_owner=request.target_owner,
        target_repository=request.target_repository, api_type=request.api_type,
        method_or_operation=method, path_or_operation=path,
    )
    with pytest.raises(PermissionError):
        provider.resolve(request=changed, metadata=metadata, evidence=evidence)
    assert store.calls == 0


def test_unknown_endpoint_never_retrieves_secret(
    provider_and_store, request, metadata, evidence
):
    provider, store = provider_and_store
    changed = CredentialRequest(
        endpoint_id="unknown.operation", actor_identity=request.actor_identity,
        target_owner=request.target_owner,
        target_repository=request.target_repository, api_type=request.api_type,
        method_or_operation=request.method_or_operation,
        path_or_operation=request.path_or_operation,
    )
    with pytest.raises(PermissionError):
        provider.resolve(request=changed, metadata=metadata, evidence=evidence)
    assert store.calls == 0


def test_installation_token_cache_enforces_expiry_scope_and_permission():
    now = datetime.now(timezone.utc)
    cache = InstallationTokenCache()
    cache.put(EphemeralInstallationToken(
        token=b"synthetic-installation-token", owner=OWNER,
        repository=REPOSITORY, permissions=frozenset({"contents:read"}),
        expires_at=now + timedelta(minutes=10),
    ))
    assert cache.get(
        owner=OWNER, repository=REPOSITORY,
        required_permissions=frozenset({"contents:read"}), now=now,
    ) == b"synthetic-installation-token"
    with pytest.raises(KeyError):
        cache.get(
            owner=OWNER, repository="sixthu98-dev/different-repository",
            required_permissions=frozenset({"contents:read"}), now=now,
        )
    with pytest.raises(PermissionError, match="permissions"):
        cache.get(
            owner=OWNER, repository=REPOSITORY,
            required_permissions=frozenset({"contents:write"}), now=now,
        )
    with pytest.raises(PermissionError, match="expired"):
        cache.get(
            owner=OWNER, repository=REPOSITORY,
            required_permissions=frozenset(), now=now + timedelta(minutes=11),
        )
