# ADR-SEC-SELFHOSTED-001: Self-hosted Secret Custody and Workload Identity

- **Status:** PROPOSED — Kubernetes runtime target recorded; security and infrastructure approval pending
- **Date:** 2026-12-13
- **Scope:** Self-hosted enterprise deployment only
- **Related:** Issue #29; PR #30; PR #31 (provider-neutral contracts only); [architecture overview](README.md)

## Decision summary

The requester has selected **Kubernetes / Container Platform** as the intended deployment runtime for both Orchestrator and Broker.

This is a runtime-target decision only. It does not approve the production trust model, infrastructure topology, Vault/SPIRE deployment, operational owners, adapter implementation, or production execution. The concrete decisions below are proposed defaults for review and must be explicitly approved by the authorized Self-hosted Platform Owner and Security/PKI Owner before implementation.

| Concern | Recorded direction | Approval state |
|---|---|---|
| Runtime | Kubernetes / Container Platform for Orchestrator and Broker | Requester-selected; cluster/topology details pending |
| Secret manager | HashiCorp Vault | Candidate; deployment and operational approval pending |
| Broker Vault authentication | Vault Kubernetes auth, bound to the Broker namespace and ServiceAccount, with short-lived Vault tokens | Proposed; Vault configuration and owner approval pending |
| Workload identity | SPIFFE/SPIRE with Kubernetes workload attestation | Proposed; trust domain, attestation and owner approval pending |
| Service mTLS | Mutual X.509-SVID authentication between Orchestrator and Broker | Proposed; trust bundle, peer IDs and authorization approval pending |
| Audit | Vault audit device plus sanitized application security audit | Proposed; retention, immutability and access ownership pending |

## Context

Self-hosted is an approved deployment environment. The requester has now identified Kubernetes / Container Platform as the intended runtime for Orchestrator and Broker. The actual cluster distribution, topology, namespaces, service accounts, Vault control plane, SPIRE trust domain, CA operations, and accountable operational teams have not yet been confirmed.

PR #31 remains limited to provider-neutral contracts and unit tests. It must not acquire Vault/SPIRE SDK dependencies, Kubernetes-specific adapter code, runtime wiring, transport implementation, or production Security E2E. This environment-specific ADR remains in the documentation scope of PR #30.

## Proposed target trust architecture

1. Kubernetes authenticates the Broker workload through its dedicated ServiceAccount identity.
2. Broker authenticates to Vault using the Vault Kubernetes auth method. Vault role bindings must constrain the exact cluster, namespace, ServiceAccount, audience, and permitted secret policy. Vault issues short-lived, renewable credentials; no static Vault token or shared bootstrap secret is a permanent workload identity.
3. SPIRE Server and SPIRE Agents establish workload identity. Kubernetes workload attestation and registration selectors bind the Broker and Orchestrator identities to their actual cluster workloads; workloads must not be able to self-assert arbitrary SPIFFE IDs.
4. SPIRE issues X.509-SVIDs for both Orchestrator and Broker. The exact trust domain and URI SAN values are deployment decisions and must be recorded before rollout. Suggested URI structure: `spiffe://<approved-trust-domain>/ns/<namespace>/sa/<service-account>`.
5. Orchestrator-to-Broker communication uses mutual TLS. Each side validates the peer certificate chain against the approved SPIFFE trust bundle, checks trust domain, exact expected URI SAN, validity period, and authorization policy. NetworkPolicy/service-mesh controls are defense in depth and do not replace application-level peer authorization.
6. Broker alone receives access to the narrowly scoped signing-key and database-credential paths required for its function. Orchestrator receives neither those secret values nor Vault policy access to those paths.
7. Broker validates and authorizes each request before accessing PostgreSQL. PostgreSQL tenant isolation, signed tenant context, transaction-local cleanup, connection-pool reset, and FORCE ROW LEVEL SECURITY remain mandatory.

These are proposed architecture choices, not evidence that Vault, SPIRE, Kubernetes, or mTLS have been deployed or tested.

## Required infrastructure decisions before implementation

### Kubernetes runtime and topology

- Kubernetes distribution/version and deployment boundary: [Platform Owner to specify]
- Cluster topology, environment separation, namespaces, and network boundaries: [Platform Owner to specify]
- Orchestrator and Broker workload deployment model, replicas, availability zones/nodes, and service exposure: [Platform Owner to specify]
- Dedicated ServiceAccounts, projected token audience, token rotation behavior, and admission/security controls: [Platform Owner to specify]
- NetworkPolicy or service-mesh role and ingress/egress policy: [Platform Owner to specify]

### Vault deployment and authentication

- Vault HA topology, storage backend, seal/unseal mechanism, KMS/HSM dependency if any, backup and recovery: [Vault Owner to specify]
- Vault Kubernetes auth configuration, Kubernetes API reviewer-token strategy, issuer/audience validation, and cluster binding: [Vault Owner to specify]
- Exact Broker auth role binding (cluster, namespace, ServiceAccount, audience), token TTL, renewal, and revocation behavior: [Vault Owner to specify]
- Secret namespace/path layout, exact read/write capabilities, versioning, response wrapping, and audit policy: [Vault Owner and Security Owner to approve]
- PostgreSQL verifier-key provisioning, version ownership, recovery, and separation of duties: [Database Owner and Security Owner to approve]

### SPIFFE/SPIRE and mTLS trust boundary

- SPIFFE trust domain and SPIRE Server/Agent HA topology: [Security/PKI Owner to specify]
- Kubernetes node/workload attestation mechanism and registration authority; selectors for Orchestrator and Broker: [Security/PKI Owner to specify]
- Exact Orchestrator and Broker SPIFFE IDs / X.509-SVID URI SANs: [Security/PKI Owner and Runtime Owner to approve]
- Trust-bundle distribution, rotation, overlap, revocation, CA rollover, and stale-bundle behavior: [Security/PKI Owner to specify]
- Peer authorization matrix: Orchestrator may call only approved Broker endpoints; Broker accepts only the approved Orchestrator identity. No wildcard trust-domain or namespace-wide authorization: [Security Owner to approve]
- Behavior on SPIRE, Vault, trust-bundle, or control-plane outage: fail closed for new authentication/secret decisions; define safe handling of already established sessions and renewal expiry: [Security Owner to approve]

### Operational ownership and approval

| Responsibility | Accountable role | Named team/person / escalation path |
|---|---|---|
| Kubernetes cluster, namespaces, ServiceAccounts, NetworkPolicy, runtime availability | Self-hosted Platform Owner | Pending assignment |
| Vault HA, auth method, secret policies, backup/recovery, audit devices | Vault Operations Owner | Pending assignment |
| SPIRE trust domain, attestation, CA/SVID lifecycle, trust bundles | Security / PKI Owner | Pending assignment |
| Broker integration, secret access, mTLS peer authorization, application audit | Application / Runtime Owner | Pending assignment |
| PostgreSQL verifier-key lifecycle, FORCE RLS and tenant-isolation controls | Database Owner | Pending assignment |
| Independent security review and acceptance | Independent Security Reviewer | Pending assignment |

No role may approve its own implementation as the independent security reviewer. Approval must identify the accountable approver, role/team, decision date, exact ADR revision/commit, accepted residual risks, and any conditions.

## Security constraints

- No static Vault token or shared bootstrap secret as permanent workload identity.
- Vault policies grant Broker only the exact secret paths and operations it requires.
- Orchestrator cannot read Broker signing keys or PostgreSQL credentials.
- SPIFFE identities are issued only after attested workload registration; caller-supplied URI values are never identity evidence.
- Broker validates X.509-SVID chain, trust domain, exact URI SAN, validity, and authorization policy.
- Trust-bundle, Vault, SPIRE, or control-plane failure must not trigger insecure fallback or bypass authentication.
- Development file injection remains isolated from production profiles.
- Secrets, tokens, private keys, and raw credentials must not appear in logs, CI artifacts, or test evidence.

## Security E2E acceptance matrix (planned, not yet executed)

- Broker receives only the intended Vault role and secret paths; Orchestrator cannot read Broker signing keys or database credentials.
- Wrong Kubernetes namespace/ServiceAccount/audience, unbound workload, or Vault policy denial fails closed.
- Wrong trust domain/SPIFFE ID, unauthorized peer, invalid/expired/revoked SVID, stale trust bundle, and mTLS handshake failure fail closed.
- SVID renewal, trust-bundle overlap/rollover, CA rotation/revocation, and Vault token renewal/revocation are exercised.
- Vault/SPIRE outage and recovery do not bypass policy or reuse expired identity material.
- HMAC key-version overlap, activation, revocation, and retirement are tested against PostgreSQL verifier versions.
- Tenant-isolation, transaction-local cleanup, pool reset, and PostgreSQL FORCE RLS regression suites pass.
- CI evidence is bound to the exact tested commit and environment, sanitized of secrets, and independently reviewable.
- Independent Security Owner and Runtime Owner acceptance is recorded before production authorization.

SEC E2E items above are acceptance requirements only; they are not evidence of executed tests.

## Approval gate and consequences

The ADR remains **PROPOSED / NOT APPROVED** until all required infrastructure decisions and named operational owners are completed and the authorized Self-hosted Platform Owner and Security/PKI Owner record approval against the exact ADR commit.

Until that approval:
- Do not create a production adapter implementation branch.
- Do not add Vault/SPIRE/Kubernetes provider SDK dependencies or production runtime wiring.
- Do not run production-like Security E2E or claim M3 Production Security Acceptance.
- Keep `Production Provider Execution = DENY`.
- Keep PR #27 and PR #28 unmerged; preserve `main` unchanged.
- Keep PR #31 strictly provider-neutral.

After formal ADR approval, the authorized sequence is: dedicated Self-hosted adapter feature branch → adapter implementation → Security E2E → commit-bound CI evidence → independent human security review → Runtime Owner / Security Owner acceptance → reassess production authorization.
