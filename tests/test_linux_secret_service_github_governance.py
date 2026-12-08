from datetime import datetime, timedelta, timezone

import pytest

from integrations.secrets.linux_secret_service import (
    CredentialMetadata,
    LinuxSecretServiceAdapter,
    SecretCollectionLocked,
    SecretMetadataConflict,
    SecretNotFound,
    SecretPromptDismissed,
    SecretServiceUnavailable,
)
from integrations.github.endpoint_validator import (
    GitHubEndpointContract,
    GitHubEndpointRegistry,
    EndpointContractError,
)
from integrations.github.credential_provider import (
    CredentialEvidence,
    CredentialRequest,
    EphemeralInstallationToken,
    GitHubCredentialPolicy,
    GitHubCredentialProvider,
    InstallationTokenCache,
)


class FakeConnection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class FakeItem:
    def __init__(self, secret, attributes):
        self.secret = secret
        self.attributes = attributes
        self.deleted = False

    def get_secret(self):
        return self.secret

    def delete(self):
        self.deleted = True


class FakeCollection:
    def __init__(self):
        self.locked = False
        self.items = []
        self.dismiss_unlock = False

    def is_locked(self):
        return self.locked

    def unlock(self, timeout=None):
        if self.dismiss_unlock:
            return True
        self.locked = False
        return False

    def create_item(self, label, attributes, secret, replace=False, content_type=None):
        if self.locked:
            raise RuntimeError("LockedException")
        if replace:
            self.items = [i for i in self.items if i.attributes != attributes]
        item = FakeItem(secret, dict(attributes))
        self.items.append(item)
        return item

    def search_items(self, attributes):
        return [
            item for item in self.items
            if all(item.attributes.get(key) == value for key, value in attributes.items())
        ]


class FakeSecretStorage:
    def __init__(self, *, available=True, collection=None):
        self.connection = FakeConnection()
        self.collection = collection or FakeCollection()
        self.available = available

    def dbus_init(self):
        return self.connection

    def check_service_availability(self, connection):
        return self.available

    def get_default_collection(self, connection):
        return self.collection


@pytest.fixture
def metadata():
    return CredentialMetadata(
        credential_id="audit-token",
        credential_type="github_pat",
        owner="sixthu98-dev",
        repository="sixthu98-dev/agentic_ai_automated_workflows",
        purpose="read-only-audit",
    )


def test_secret_adapter_stores_and_retrieves_bytes_without_secret_attributes(metadata):
    fake = FakeSecretStorage()
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    secret = b"do-not-log-this-token"
    adapter.store(metadata, secret)
    assert adapter.retrieve(metadata) == secret
    attributes = fake.collection.items[0].attributes
    assert secret.decode() not in repr(attributes)
    assert attributes["credential_id"] == metadata.credential_id
    assert fake.collection.items[0].secret == secret


def test_secret_adapter_refuses_implicit_replacement(metadata):
    fake = FakeSecretStorage()
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    adapter.store(metadata, b"first")
    with pytest.raises(SecretMetadataConflict):
        adapter.store(metadata, b"second")
    assert len(fake.collection.items) == 1
    assert fake.collection.items[0].secret == b"first"


def test_secret_adapter_fails_closed_when_collection_locked(metadata):
    fake = FakeSecretStorage()
    fake.collection.locked = True
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    with pytest.raises(SecretCollectionLocked):
        adapter.retrieve(metadata)


def test_secret_adapter_unlock_requires_explicit_call(metadata):
    fake = FakeSecretStorage()
    fake.collection.locked = True
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    with pytest.raises(SecretCollectionLocked):
        adapter.retrieve(metadata)
    adapter.unlock_collection(timeout=5)
    assert fake.collection.locked is False


def test_secret_adapter_rejects_dismissed_unlock_prompt():
    fake = FakeSecretStorage()
    fake.collection.locked = True
    fake.collection.dismiss_unlock = True
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    with pytest.raises(SecretPromptDismissed):
        adapter.unlock_collection(timeout=5)


def test_secret_adapter_rejects_unavailable_service(metadata):
    fake = FakeSecretStorage(available=False)
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    with pytest.raises(SecretServiceUnavailable):
        adapter.retrieve(metadata)


def test_secret_adapter_rejects_missing_or_ambiguous_items(metadata):
    fake = FakeSecretStorage()
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    with pytest.raises(SecretNotFound):
        adapter.retrieve(metadata)
    fake.collection.items.extend([
        FakeItem(b"one", metadata.attributes()),
        FakeItem(b"two", metadata.attributes()),
    ])
    with pytest.raises(SecretMetadataConflict):
        adapter.retrieve(metadata)


def test_secret_adapter_closes_dbus_connection():
    fake = FakeSecretStorage()
    adapter = LinuxSecretServiceAdapter(secretstorage_module=fake)
    adapter._get_collection()
    adapter.close()
    assert fake.connection.closed


def test_metadata_rejects_owner_repository_mismatch():
    with pytest.raises(ValueError, match="owner"):
        CredentialMetadata("x", "github_pat", "owner-a", "owner-b/repo", "audit")


def endpoint_registry():
    return GitHubEndpointRegistry((GitHubEndpointContract(
        endpoint_id="repo.contents.read",
        api_type="REST",
        method_or_operation="GET",
        path_or_operation="/repos/sixthu98-dev/agentic_ai_automated_workflows/contents/README.md",
        accepted_credential_types=frozenset({"github_pat", "github_app_installation_token"}),
        required_permissions=frozenset({"contents:read"}),
        resource_scope="repository",
    ),))


def request():
    return CredentialRequest(
        endpoint_id="repo.contents.read",
        actor_identity="operator-1",
        target_owner="sixthu98-dev",
        target_repository="sixthu98-dev/agentic_ai_automated_workflows",
        api_type="REST",
        method_or_operation="GET",
        path_or_operation="/repos/sixthu98-dev/agentic_ai_automated_workflows/contents/README.md",
    )


def evidence(**overrides):
    values = {
        "verified": True,
        "identity": "sixthu98-dev",
        "owner": "sixthu98-dev",
        "repository": "sixthu98-dev/agentic_ai_automated_workflows",
        "permissions": frozenset({"contents:read"}),
        "actor_authorized": True,
    }
    values.update(overrides)
    return CredentialEvidence(**values)


def test_endpoint_registry_denies_unknown_operation():
    with pytest.raises(EndpointContractError):
        endpoint_registry().get("repo.contents.write")


def test_credential_policy_allows_matching_verified_evidence(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    result = policy.evaluate(request=request(), metadata=metadata, evidence=evidence())
    assert result.outcome == "ALLOW"


def test_credential_policy_escalates_unverified_identity(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    result = policy.evaluate(
        request=request(), metadata=metadata, evidence=evidence(verified=False)
    )
    assert result.outcome == "ESCALATE"


def test_credential_policy_denies_wrong_repository(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    result = policy.evaluate(
        request=request(), metadata=metadata,
        evidence=evidence(repository="sixthu98-dev/other"),
    )
    assert result.outcome == "DENY"


def test_credential_policy_denies_endpoint_path_mismatch(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    changed_request = CredentialRequest(
        endpoint_id="repo.contents.read", actor_identity="operator-1",
        target_owner="sixthu98-dev",
        target_repository="sixthu98-dev/agentic_ai_automated_workflows",
        api_type="REST", method_or_operation="DELETE",
        path_or_operation="/repos/sixthu98-dev/agentic_ai_automated_workflows/contents/README.md",
    )
    assert policy.evaluate(
        request=changed_request, metadata=metadata, evidence=evidence()
    ).outcome == "DENY"


def test_credential_policy_denies_actor_without_credential_authority(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    assert policy.evaluate(
        request=request(), metadata=metadata,
        evidence=evidence(actor_authorized=False),
    ).outcome == "DENY"


def test_credential_policy_denies_missing_permission(metadata):
    policy = GitHubCredentialPolicy(endpoint_registry())
    result = policy.evaluate(
        request=request(), metadata=metadata,
        evidence=evidence(permissions=frozenset()),
    )
    assert result.outcome == "DENY"


def test_credential_provider_does_not_retrieve_before_allow(metadata):
    class Store:
        called = False

        def retrieve(self, item):
            self.called = True
            return b"secret"

    store = Store()
    provider = GitHubCredentialProvider(
        secret_store=store,
        policy=GitHubCredentialPolicy(endpoint_registry()),
    )
    with pytest.raises(PermissionError):
        provider.resolve(
            request=request(), metadata=metadata,
            evidence=evidence(verified=False),
        )
    assert store.called is False


def test_credential_provider_resolves_only_after_allow(metadata):
    class Store:
        def retrieve(self, item):
            return b"opaque-secret"

    provider = GitHubCredentialProvider(
        secret_store=Store(), policy=GitHubCredentialPolicy(endpoint_registry())
    )
    assert provider.resolve(
        request=request(), metadata=metadata, evidence=evidence()
    ) == b"opaque-secret"


def test_installation_token_cache_checks_scope_permission_and_expiry():
    now = datetime.now(timezone.utc)
    cache = InstallationTokenCache()
    token_entry = EphemeralInstallationToken(
        token=b"ephemeral",
        owner="sixthu98-dev",
        repository="sixthu98-dev/agentic_ai_automated_workflows",
        permissions=frozenset({"contents:read"}),
        expires_at=now + timedelta(minutes=30),
    )
    assert "ephemeral" not in repr(token_entry)
    cache.put(token_entry)
    assert cache.get(
        owner="sixthu98-dev",
        repository="sixthu98-dev/agentic_ai_automated_workflows",
        required_permissions=frozenset({"contents:read"}),
        now=now,
    ) == b"ephemeral"
    with pytest.raises(KeyError):
        cache.get(owner="other", repository="other/repo", required_permissions=frozenset(), now=now)
    with pytest.raises(PermissionError, match="permissions"):
        cache.get(
            owner="sixthu98-dev",
            repository="sixthu98-dev/agentic_ai_automated_workflows",
            required_permissions=frozenset({"contents:write"}),
            now=now,
        )
    with pytest.raises(PermissionError, match="expired"):
        cache.get(
            owner="sixthu98-dev",
            repository="sixthu98-dev/agentic_ai_automated_workflows",
            required_permissions=frozenset(),
            now=now + timedelta(hours=1),
        )
