# ADR-SEC-SELFHOSTED-001: Self-hosted Secret Custody and Workload Identity

- **Status:** PROPOSED — implementation blocked pending infrastructure decision
- **Date:** 2026-12-13
- **Scope:** Self-hosted enterprise deployment only
- **Related:** Issue #29; [architecture overview](README.md)

## Context

Self-hosted is an approved deployment environment, but infrastructure, orchestrator, cluster model, trust domains, certificate authority, and secret-management control plane have not been selected. A self-hosted adapter cannot safely be chosen without these facts.

## Candidate mapping (not selected)

| Concern | Candidate | Selection condition |
|---|---|---|
| Secret management | HashiCorp Vault | Confirm HA topology, storage/seal model, auth method, and operational ownership |
| Workload identity | SPIFFE/SPIRE | Confirm trust domains, node/workload attestation, registration authority, and SVID lifecycle |
| Runtime | Kubernetes, VM/systemd, or other managed platform | Select from actual enterprise topology |
| mTLS | SPIFFE X.509-SVID or approved service-mesh CA | Confirm trust-bundle distribution, rotation, revocation, and authorization |
| Audit | Vault audit devices plus sanitized application audit | Define immutable retention, access control, and alerting |

Vault and SPIFFE/SPIRE are candidates only, not approved products.

## Required decisions before adapter implementation

- Runtime/orchestrator and deployment topology: [Kubernetes / VM / bare metal / other — decide]
- Vault deployment/HA model, storage backend, seal/unseal and recovery ownership: [decide]
- Vault authentication method for Broker workload: [Kubernetes auth / JWT auth / other — decide]
- Secret path namespace, policies, token TTL/renewal, and response wrapping: [decide]
- SPIFFE trust domain, SPIRE server/agent topology, node/workload attestation, registration entries: [decide]
- X.509-SVID profile, expected URI SAN, trust-bundle distribution, and authorization policy: [decide]
- Certificate rotation, revocation, CA rollover, and outage behavior: [decide]
- PostgreSQL verifier-key owner provisioning and recovery process: [decide]
- HA, backup/restore, disaster recovery, audit retention, and break-glass controls: [decide]

## Security constraints

- Do not use static Vault tokens or shared bootstrap secrets as permanent workload identity.
- Restrict Vault policies to exact Broker secret paths and required operations.
- Orchestrator must not have policy access to Broker signing keys or PostgreSQL credentials.
- SPIFFE identity must be bound to attested workload registration, not caller-selected URI values.
- Broker validates X.509-SVID chain, trust domain, URI SAN, validity, and authorization policy.
- Trust-bundle or Vault outage behavior must be explicit and fail closed for secret/identity decisions.
- Keep development file injection isolated from production profiles.

## Verification required

- Broker receives only expected Vault policy and workload identity.
- Orchestrator cannot read Broker secrets.
- Wrong trust domain/SPIFFE ID, invalid/expired/revoked SVID, denied path, Vault outage, and stale trust bundle fail closed.
- SVID renewal and trust-bundle rollover are tested.
- HMAC key-version overlap, activation, revocation, and retirement are tested against PostgreSQL verifier versions.
- Tenant-isolation, transaction-local cleanup, pool reset, and FORCE RLS regression suite passes.
- Sanitized CI evidence and independent security review attached.

## Consequences

No self-hosted production adapter or Vault/SPIFFE SDK dependency may be added until infrastructure and trust decisions are completed and approved.
