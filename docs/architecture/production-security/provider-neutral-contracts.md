# Provider-Neutral Contracts

**Status:** Interface specification; not a production implementation.

## 1. Design rules

- Shared core depends on protocols and domain types, not cloud SDKs.
- Provider adapters are injected at the Broker composition root.
- Secret references are logical identifiers, not provider URLs or credentials.
- Secret material remains inside the Broker trust boundary and is never serialized into API responses, logs, traces, or audit payloads.
- Provider-native exceptions map to stable domain errors.
- No implicit fallback to environment variables, mounted files, anonymous access, or another provider is permitted in production.
- Local file/test adapters are allowed only in explicitly non-production profiles.
- The interface exposes no list-all-secrets, arbitrary provider paths, or credential-export operation to request handlers.

## 2. Illustrative Python contract

~~~python
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Protocol


@dataclass(frozen=True)
class SecretRef:
    name: str
    version: str | None = None


@dataclass(frozen=True)
class SecretMetadata:
    name: str
    version: str
    created_at: datetime | None
    expires_at: datetime | None
    revoked: bool
    labels: Mapping[str, str]


@dataclass(frozen=True)
class SecretMaterial:
    # Broker-process scoped; never serialize or log value.
    value: bytes
    metadata: SecretMetadata


class SecretProvider(Protocol):
    async def get_secret(self, ref: SecretRef) -> SecretMaterial:
        """Resolve an exact or policy-selected version."""

    async def get_metadata(self, ref: SecretRef) -> SecretMetadata:
        """Return non-secret version/status metadata only."""
~~~

## 3. Stable error taxonomy

Adapters map native failures into SecretNotFound, SecretAccessDenied, SecretVersionUnavailable, SecretExpired, SecretRevoked, SecretProviderUnavailable, SecretIntegrityFailure, or SecretConfigurationError.

All failures preventing valid credential/key establishment are fail-closed. Exception messages must not contain secret values or raw provider response bodies.

## 4. Workload identity contracts

~~~python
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


@dataclass(frozen=True)
class IdentityEvidence:
    peer_certificate_chain: tuple[bytes, ...]
    presented_identity_token: str | None
    observed_at: datetime


class WorkloadIdentityVerifier(Protocol):
    async def verify_peer(
        self, evidence: IdentityEvidence, expected_audience: str
    ) -> PeerIdentity:
        """Validate chain, validity, trust domain, SAN/URI, and audience."""


class WorkloadAuthorizer(Protocol):
    async def authorize(
        self, identity: PeerIdentity, action: str, resource: str
    ) -> bool:
        """Apply explicit identity-to-action/resource policy."""
~~~

Implementations validate certificate chain, validity window, trust anchor, SAN/URI identity, expected audience, and revocation policy. A verified identity must still pass explicit Broker authorization.

## 5. Rotation contract

~~~text
ACTIVE(vN)
  -> STAGED(vN+1)
  -> OVERLAP(vN, vN+1)
  -> ACTIVE(vN+1)
  -> RETIRED(vN)
~~~

- New signing operations use the active key version only.
- Verification accepts only the explicitly configured overlap set.
- PostgreSQL verifier material and key IDs must be provisioned before Broker activation.
- Retirement waits for the overlap window and in-flight work policy.
- Revocation overrides overlap and immediately rejects the revoked version.
- Rotation failure never silently extends an expired key or downgrades to an unversioned secret.

## 6. Secret ownership and access matrix

| Material | Authorized runtime | Explicitly prohibited |
|---|---|---|
| Broker HMAC signing key | Trusted Connection Broker only | Orchestrator, general workers, CI |
| PostgreSQL broker runtime credential | Trusted Connection Broker only | Orchestrator, general workers, CI |
| Orchestrator workload identity | Orchestrator workload; verifier sees peer evidence | Secret-bearing Broker API response |
| PostgreSQL verifier key | DB-owner/migration provisioning path | Runtime DB role |
| Identity-provider verification metadata/JWKS | Broker identity validation component | Untrusted caller control |

## 7. Audit events

Emit sanitized events for secret resolution, access denial, identity validation, authorization decision, key activation, overlap start/end, revocation, certificate renewal, provider outage, and recovery.

Required common fields: event_type, timestamp, environment, workload_id, resource_ref (non-secret identifier), version_id, decision, reason_code, trace_id.

Never include secret bytes, private key material, bearer tokens, or raw provider payloads.
