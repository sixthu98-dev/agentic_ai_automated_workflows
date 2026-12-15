# ADR-SEC-AWS-001: AWS Secret Custody and Workload Identity

- **Status:** PROPOSED — implementation blocked pending runtime decision
- **Date:** 2026-12-13
- **Scope:** AWS enterprise deployment only
- **Related:** Issue #29; [architecture overview](README.md)

## Context

AWS is an approved deployment environment. Concrete runtime, network topology, Broker placement, and Orchestrator placement have not been approved. This ADR records candidate mappings and mandatory decision fields; it does not authorize adapter implementation.

## Candidate mapping (not selected)

| Concern | Candidate | Selection condition |
|---|---|---|
| Secret storage | AWS Secrets Manager | Select after runtime and access-path review |
| Key-management boundary | AWS KMS | Decide whether signing keys are generated/used through KMS or retrieved as Broker-only material; verify cryptographic compatibility |
| Runtime identity | ECS task role, EKS Pod Identity, or applicable native AWS workload identity | Choose only after runtime is confirmed |
| Orchestrator-to-Broker mTLS | Platform/service-mesh CA or SPIFFE/SPIRE | Select separately from Secret Manager access identity |
| Audit | CloudTrail plus sanitized application audit | Define retention, export, correlation, and alerting |

## Required decisions before adapter implementation

- Runtime/orchestrator: [ECS / EKS / EC2 / other — decide]
- Broker deployment topology and network boundary: [decide]
- Secret Manager and region/account strategy: [decide]
- Broker role trust policy and exact secret/KMS resource scope: [decide]
- Secret access authentication path and token lifetime: [decide]
- mTLS CA, certificate profile, SAN/URI identity, trust bundle, and peer authorization policy: [decide]
- Certificate issuance, renewal, rotation, revocation, and outage behavior: [decide]
- HMAC signing-key custody and PostgreSQL verifier-key provisioning: [decide]
- Multi-account, disaster recovery, audit retention, and break-glass controls: [decide]

## Security constraints

- Use short-lived workload credentials; do not commit static AWS access keys.
- Scope the Broker role to exact secret and cryptographic operations.
- Orchestrator identity cannot read Broker signing keys or PostgreSQL credentials.
- Separate Secret Manager authentication from Orchestrator-to-Broker peer authentication.
- Fail closed on identity, Secrets Manager, KMS, trust-bundle, or revocation-check failures under the approved availability policy.
- Do not assume KMS can replace the current HMAC verifier design without explicit cryptographic and PostgreSQL integration review.

## Verification required

- Positive Broker role access to approved secret references only.
- Negative Orchestrator role access to Broker signing key and database credential.
- Wrong role/account/audience, expired identity, denied secret, unavailable service, and revoked key fail closed.
- mTLS validates certificate chain and exact workload SAN/URI identity.
- Key-version overlap, activation, revocation, and retirement are tested against PostgreSQL verifier versions.
- Tenant-isolation, transaction-local cleanup, pool reset, and FORCE RLS regression suite passes.
- Sanitized CI evidence and independent security review attached.

## Consequences

No AWS production adapter or SDK dependency may be added until required decisions are completed and approved.
