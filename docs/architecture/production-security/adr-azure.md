# ADR-SEC-AZURE-001: Azure Secret Custody and Workload Identity

- **Status:** PROPOSED — implementation blocked pending runtime decision
- **Date:** 2026-12-13
- **Scope:** Microsoft Azure enterprise deployment only
- **Related:** Issue #29; [architecture overview](README.md)

## Context

Azure is an approved deployment environment. Concrete runtime, network topology, Broker placement, and Orchestrator placement have not been approved. This ADR records candidate mappings and mandatory decision fields; it does not authorize adapter implementation.

## Candidate mapping (not selected)

| Concern | Candidate | Selection condition |
|---|---|---|
| Secret storage | Azure Key Vault | Select after runtime, tenant/subscription, network, and access-path review |
| Key-management boundary | Key Vault-backed key or secret material | Decide between supported cryptographic operation and Broker-only material retrieval; verify PostgreSQL verifier compatibility |
| Runtime identity | Microsoft Entra Workload ID or Managed Identity | Select according to AKS, Container Apps, VM, or confirmed runtime |
| Orchestrator-to-Broker mTLS | SPIFFE/SPIRE or approved service-mesh/platform CA | Select separately from Key Vault access identity |
| Audit | Azure diagnostic settings plus sanitized application audit | Define retention, export, correlation, and alerting |

## Required decisions before adapter implementation

- Runtime/orchestrator: [AKS / Container Apps / VM / other — decide]
- Broker deployment topology, private endpoints, DNS, and network boundary: [decide]
- Key Vault tenant/subscription/region and availability strategy: [decide]
- Entra workload identity federation or managed identity binding: [decide]
- Exact Key Vault data-plane permissions and resource scope: [decide]
- mTLS CA, certificate profile, SAN/URI identity, trust bundle, and authorization policy: [decide]
- Certificate issuance, renewal, rotation, revocation, and outage behavior: [decide]
- Signing-key custody and separate PostgreSQL verifier-key provisioning: [decide]
- Cross-region recovery, audit retention, and break-glass controls: [decide]

## Security constraints

- Prefer managed/federated workload identity and short-lived tokens; do not use committed client secrets.
- Grant Broker only required Key Vault secret/key operations.
- Orchestrator cannot access Broker signing material or PostgreSQL credentials.
- Key Vault authorization and mTLS peer authentication are independent controls.
- Validate certificate chain, expiry, trust domain, and exact SAN/URI identity at Broker.
- Fail closed on identity, Key Vault, trust-bundle, or revocation failures under the approved availability policy.
- Do not assume Key Vault key operations can replace the current HMAC verifier design without cryptographic and PostgreSQL compatibility review.

## Verification required

- Positive Broker managed/federated identity access to approved secret references only.
- Negative Orchestrator access to signing key and database credential.
- Wrong workload/tenant/audience, invalid/expired/revoked certificate, denied secret, and service outage fail closed.
- mTLS identity authorization and certificate rotation/revocation are exercised end to end.
- Key-version overlap, activation, revocation, and retirement are tested against PostgreSQL verifier versions.
- Tenant-isolation, transaction-local cleanup, pool reset, and FORCE RLS regression suite passes.
- Sanitized CI evidence and independent security review attached.

## Consequences

No Azure production adapter or SDK dependency may be added until required decisions are completed and approved.
