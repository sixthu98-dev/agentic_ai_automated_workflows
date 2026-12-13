"""Provider-neutral security contracts; deliberately contains no provider SDKs."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import Mapping, Protocol, runtime_checkable


def _require_aware_datetime(value: datetime | None, field_name: str) -> None:
    if value is not None and (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError(f\"{field_name} must be a timezone-aware datetime\")


@dataclass(frozen=True)
class SecretRef:
    """Logical secret identifier; never a provider URL or credential."""

    name: str
    version: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("secret name is required")
        if self.version is not None and not self.version.strip():
            raise ValueError("secret version must be non-empty when supplied")


@dataclass(frozen=True)
class SecretMetadata:
    name: str
    version: str
    created_at: datetime | None = None
    expires_at: datetime | None = None
    revoked: bool = False
    labels: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.version.strip():
            raise ValueError("secret name and version are required")
        _require_aware_datetime(self.created_at, "created_at")
        _require_aware_datetime(self.expires_at, "expires_at")
        if self.created_at is not None and self.expires_at is not None and self.expires_at <= self.created_at:
            raise ValueError("secret expiry must be later than creation")
        copied_labels = dict(self.labels)
        if any(not isinstance(k, str) or not isinstance(v, str) for k, v in copied_labels.items()):
            raise ValueError("secret metadata labels must contain string keys and values")
        object.__setattr__(self, "labels", MappingProxyType(copied_labels))


@dataclass(frozen=True)
class SecretMaterial:
    # Excluding value from repr prevents accidental disclosure in logs/debug output.
    value: bytes = field(repr=False)
    metadata: SecretMetadata

    def __post_init__(self) -> None:
        if not isinstance(self.value, bytes) or not self.value:
            raise ValueError("secret material must be non-empty bytes")
        if self.metadata.revoked:
            raise ValueError("revoked secret material cannot be returned")


class SecretProviderError(Exception):
    """Safe, provider-neutral failure; native exception text must not be chained."""

    code = "secret_provider_error"

    def __init__(self) -> None:
        super().__init__(self.code)


class SecretNotFound(SecretProviderError):
    code = "secret_not_found"


class SecretAccessDenied(SecretProviderError):
    code = "secret_access_denied"


class SecretVersionUnavailable(SecretProviderError):
    code = "secret_version_unavailable"


class SecretExpired(SecretProviderError):
    code = "secret_expired"


class SecretRevoked(SecretProviderError):
    code = "secret_revoked"


class SecretProviderUnavailable(SecretProviderError):
    code = "secret_provider_unavailable"


class SecretIntegrityFailure(SecretProviderError):
    code = "secret_integrity_failure"


class SecretConfigurationError(SecretProviderError):
    code = "secret_configuration_error"


@runtime_checkable
class SecretProvider(Protocol):
    async def get_secret(self, ref: SecretRef) -> SecretMaterial: ...

    async def get_metadata(self, ref: SecretRef) -> SecretMetadata: ...


@dataclass(frozen=True)
class PeerIdentity:
    issuer: str
    subject: str
    audience: str
    identity_uri: str
    trust_domain: str
    not_before: datetime
    expires_at: datetime
    certificate_fingerprint: str

    def __post_init__(self) -> None:
        required = (
            self.issuer, self.subject, self.audience, self.identity_uri,
            self.trust_domain, self.certificate_fingerprint,
        )
        if any(not item.strip() for item in required):
            raise ValueError("peer identity fields are required")
        _require_aware_datetime(self.not_before, "not_before")
        _require_aware_datetime(self.expires_at, "expires_at")
        if self.expires_at <= self.not_before:
            raise ValueError("peer identity expiry must be later than not-before")


@dataclass(frozen=True)
class IdentityEvidence:
    peer_certificate_chain: tuple[bytes, ...]
    observed_at: datetime
    presented_identity_token: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.peer_certificate_chain or any(
            not isinstance(cert, bytes) or not cert for cert in self.peer_certificate_chain
        ):
            raise ValueError("a non-empty peer certificate chain is required")
        _require_aware_datetime(self.observed_at, "observed_at")


@runtime_checkable
class WorkloadIdentityVerifier(Protocol):
    async def verify_peer(
        self, evidence: IdentityEvidence, expected_audience: str
    ) -> PeerIdentity: ...


@runtime_checkable
class WorkloadAuthorizer(Protocol):
    async def authorize(self, identity: PeerIdentity, action: str, resource: str) -> bool: ...


@dataclass(frozen=True)
class RotationSnapshot:
    """Pure rotation state. No key bytes or provider-specific handles are stored."""

    active_version: str | None
    staged_version: str | None = None
    overlap_versions: tuple[str, ...] = ()
    revoked_versions: frozenset[str] = frozenset()
    retired_versions: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        versions = tuple(v for v in (self.active_version, self.staged_version) if v is not None)
        if any(not v.strip() for v in versions + self.overlap_versions):
            raise ValueError("rotation versions must be non-empty")
        if any(not version.strip() for version in self.revoked_versions | self.retired_versions):
            raise ValueError("retired and revoked versions must be non-empty")
        if len(set(self.overlap_versions)) != len(self.overlap_versions):
            raise ValueError("overlap versions must be unique")
        if self.active_version is not None and self.active_version == self.staged_version:
            raise ValueError("active and staged versions must differ")
        if set(versions) & (self.revoked_versions | self.retired_versions):
            raise ValueError("retired or revoked versions cannot be active or staged")
        if set(self.overlap_versions) & (self.revoked_versions | self.retired_versions):
            raise ValueError("retired or revoked versions cannot remain in overlap")
        if self.overlap_versions and (
            (self.active_version is not None and self.active_version not in self.overlap_versions)
            or (self.staged_version is not None and self.staged_version not in self.overlap_versions)
        ):
            raise ValueError("active and staged versions must be represented in an existing overlap")

    def stage(self, version: str) -> "RotationSnapshot":
        if not version.strip() or version == self.active_version:
            raise ValueError("staged version must be new and non-empty")
        if self.staged_version is not None:
            raise ValueError("a rotation is already staged")
        if version in self.revoked_versions or version in self.retired_versions or version in self.overlap_versions:
            raise ValueError("previously used, retired, or revoked version cannot be re-staged")
        if self.overlap_versions and self.overlap_versions != (self.active_version,):
            raise ValueError("retire prior overlap versions before staging another rotation")
        return replace(self, staged_version=version)

    def begin_overlap(self) -> "RotationSnapshot":
        if self.active_version is None or self.staged_version is None:
            raise ValueError("active and staged versions are required for overlap")
        if self.overlap_versions and self.overlap_versions != (self.active_version,):
            raise ValueError("prior overlap versions must be retired before beginning another overlap")
        return replace(
            self,
            overlap_versions=(self.active_version, self.staged_version),
        )

    def activate_staged(self) -> "RotationSnapshot":
        if (
            self.active_version is None
            or self.staged_version is None
            or self.active_version not in self.overlap_versions
            or self.staged_version not in self.overlap_versions
        ):
            raise ValueError("both versions must be in overlap before activation")
        return replace(self, active_version=self.staged_version, staged_version=None)

    def retire(self, version: str) -> "RotationSnapshot":
        if version == self.active_version or version not in self.overlap_versions:
            raise ValueError("only a non-active overlapping version can be retired")
        return replace(
            self,
            overlap_versions=tuple(v for v in self.overlap_versions if v != version),
            retired_versions=self.retired_versions | {version},
        )

    def revoke(self, version: str) -> "RotationSnapshot":
        if not version.strip():
            raise ValueError("revoked version is required")
        return replace(
            self,
            active_version=None if self.active_version == version else self.active_version,
            staged_version=None if self.staged_version == version else self.staged_version,
            overlap_versions=tuple(v for v in self.overlap_versions if v != version),
            revoked_versions=self.revoked_versions | {version},
            retired_versions=self.retired_versions - {version},
        )
