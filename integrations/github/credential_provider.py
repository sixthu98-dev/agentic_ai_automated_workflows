"""IPL-gated GitHub credential resolution and ephemeral token cache.

Live token identity/permission evidence must come from a separately governed
GitHub validation operation. Metadata or a stored secret is not proof of
identity, repository scope, or permission.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from typing import Literal

from integrations.secrets.linux_secret_service import (
    CredentialMetadata,
    LinuxSecretServiceAdapter,
)
from integrations.github.endpoint_validator import (
    GitHubEndpointRegistry,
    EndpointContractError,
)


@dataclass(frozen=True)
class CredentialEvidence:
    """Previously validated, non-secret identity and permission evidence."""

    verified: bool
    identity: str
    owner: str
    repository: str
    permissions: frozenset[str]
    actor_authorized: bool


@dataclass(frozen=True)
class CredentialRequest:
    endpoint_id: str
    actor_identity: str
    target_owner: str
    target_repository: str
    api_type: str
    method_or_operation: str
    path_or_operation: str


@dataclass(frozen=True)
class CredentialDecision:
    outcome: Literal["ALLOW", "DENY", "ESCALATE"]
    reason: str

    @property
    def allowed(self) -> bool:
        return self.outcome == "ALLOW"


class GitHubCredentialPolicy:
    """Authorize credential use against exact endpoint and resource contracts."""

    def __init__(self, registry: GitHubEndpointRegistry) -> None:
        self._registry = registry

    @staticmethod
    def _matches_rest_path(template: str, actual: str, owner: str, repository: str) -> bool:
        if not all(isinstance(value, str) and value for value in (template, actual, owner, repository)):
            return False
        if "/" not in repository:
            return False
        repo_owner, repo_name = repository.split("/", 1)
        if repo_owner.casefold() != owner.casefold():
            return False
        pattern = re.escape(template)
        pattern = pattern.replace(r"\{owner\}", re.escape(owner))
        pattern = pattern.replace(r"\{repo\}", re.escape(repo_name))
        pattern = pattern.replace(r"\{path\}", r".+")
        if re.search(r"\{[^{}]+\}", pattern):
            return False
        return re.fullmatch(pattern, actual, flags=re.IGNORECASE) is not None

    def evaluate(
        self,
        *,
        request: CredentialRequest,
        metadata: CredentialMetadata,
        evidence: CredentialEvidence,
    ) -> CredentialDecision:
        try:
            endpoint = self._registry.get(request.endpoint_id)
        except EndpointContractError:
            return CredentialDecision("DENY", "GitHub endpoint is not registered")
        if not isinstance(request.actor_identity, str) or not request.actor_identity.strip():
            return CredentialDecision("DENY", "requesting actor identity is missing")
        if request.api_type != endpoint.api_type:
            return CredentialDecision("DENY", "request API type does not match endpoint contract")
        if endpoint.api_type == "REST":
            if request.method_or_operation.upper() != endpoint.method_or_operation.upper():
                return CredentialDecision("DENY", "request method does not match endpoint contract")
            if not self._matches_rest_path(
                endpoint.path_or_operation,
                request.path_or_operation,
                request.target_owner,
                request.target_repository,
            ):
                return CredentialDecision("DENY", "request path does not match endpoint resource scope")
        elif request.path_or_operation != endpoint.path_or_operation or request.method_or_operation != endpoint.method_or_operation:
            return CredentialDecision("DENY", "GraphQL operation does not match endpoint contract")
        if evidence.verified is not True or not isinstance(evidence.identity, str) or not evidence.identity.strip():
            return CredentialDecision("ESCALATE", "credential identity evidence is unverified")
        if evidence.actor_authorized is not True:
            return CredentialDecision("DENY", "requesting actor is not authorized to use this credential")
        if not all(isinstance(value, str) and value.strip() for value in (request.target_owner, request.target_repository, evidence.owner, evidence.repository)):
            return CredentialDecision("DENY", "credential resource scope evidence is invalid")
        if not isinstance(evidence.permissions, frozenset):
            return CredentialDecision("DENY", "credential permission evidence is invalid")
        if metadata.credential_type not in endpoint.accepted_credential_types:
            return CredentialDecision("DENY", "credential type is incompatible with endpoint")
        if evidence.owner.casefold() != request.target_owner.casefold():
            return CredentialDecision("DENY", "verified credential owner does not match target")
        if metadata.owner.casefold() != request.target_owner.casefold():
            return CredentialDecision("DENY", "credential metadata owner does not match target")
        if endpoint.resource_scope == "repository":
            target = request.target_repository
            if not target or "/" not in target:
                return CredentialDecision("DENY", "repository target is invalid")
            if evidence.repository.casefold() != target.casefold():
                return CredentialDecision("DENY", "verified repository scope does not match target")
            if metadata.repository.casefold() != target.casefold():
                return CredentialDecision("DENY", "credential repository scope does not match target")
        if not endpoint.required_permissions.issubset(evidence.permissions):
            return CredentialDecision("DENY", "verified credential permissions are insufficient")
        return CredentialDecision("ALLOW", "credential evidence satisfies endpoint contract")


class GitHubCredentialProvider:
    """Resolve PAT/App private key only after policy authorizes the request."""

    def __init__(
        self,
        *,
        secret_store: LinuxSecretServiceAdapter,
        policy: GitHubCredentialPolicy,
    ) -> None:
        self._secret_store = secret_store
        self._policy = policy

    def resolve(
        self,
        *,
        request: CredentialRequest,
        metadata: CredentialMetadata,
        evidence: CredentialEvidence,
    ) -> bytes:
        decision = self._policy.evaluate(
            request=request, metadata=metadata, evidence=evidence
        )
        if not decision.allowed:
            raise PermissionError(f"IPL denied GitHub credential resolution: {decision.reason}")
        if metadata.credential_type not in ("github_pat", "github_app_private_key"):
            raise PermissionError("only durable GitHub credentials can be resolved here")
        return self._secret_store.retrieve(metadata)


@dataclass(frozen=True)
class EphemeralInstallationToken:
    """Short-lived token kept in process memory only; never persisted here."""

    token: bytes = field(repr=False)
    owner: str
    repository: str
    permissions: frozenset[str]
    expires_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.token, bytes) or not self.token:
            raise ValueError("installation token must be non-empty bytes")
        if self.expires_at.tzinfo is None:
            raise ValueError("expires_at must be timezone-aware")


class InstallationTokenCache:
    """In-memory, scope-checked cache for GitHub App installation tokens."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], EphemeralInstallationToken] = {}

    def put(self, entry: EphemeralInstallationToken) -> None:
        key = (entry.owner.casefold(), entry.repository.casefold())
        self._entries[key] = entry

    def get(
        self,
        *,
        owner: str,
        repository: str,
        required_permissions: frozenset[str],
        now: datetime | None = None,
    ) -> bytes:
        key = (owner.casefold(), repository.casefold())
        entry = self._entries.get(key)
        current = now or datetime.now(timezone.utc)
        if entry is None:
            raise KeyError("installation token is not cached")
        if entry.expires_at <= current:
            self._entries.pop(key, None)
            raise PermissionError("installation token has expired")
        if not required_permissions.issubset(entry.permissions):
            raise PermissionError("installation token permissions are insufficient")
        return entry.token

    def discard(self, *, owner: str, repository: str) -> None:
        self._entries.pop((owner.casefold(), repository.casefold()), None)
