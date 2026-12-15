# Multi-Environment Production Secret and Workload Identity Architecture

**Status:** Architecture baseline — implementation gated  
**Scope:** AWS, Microsoft Azure, and Self-hosted enterprise deployments  
**Tracking:** [Issue #29](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/issues/29)  
**Governance:** Audit → Validate → Authorize → Execute → Verify

## 1. Decision boundary

The approved decision covers AWS, Microsoft Azure, and Self-hosted. It does not select a concrete runtime, orchestration platform, Secret Manager product, certificate authority, service mesh, or workload-identity mechanism. GCP is outside the current approved scope.

This architecture establishes shared contracts and independent environment decision records. Production SDK dependencies and provider adapters remain BLOCKED until the corresponding environment ADR approves its runtime, topology, provider, identity path, trust model, and operational controls.

## 2. Target architecture

~~~text
Orchestrator Workload
  | workload identity + mTLS
  v
Broker Client Boundary
  | authenticated request; no broker secrets
  v
Trusted Connection Broker
  |-- Peer Identity Validator
  |-- Workload Authorization Policy
  |-- SecretProvider (provider-neutral contract)
  |     |-- AWS adapter (ADR pending)
  |     |-- Azure adapter (ADR pending)
  |     '-- Self-hosted adapter (ADR pending)
  |-- Tenant Context Signer (Broker process only)
  |-- PostgreSQL Credential Resolver (Broker process only)
  |-- PostgreSQL Connection Pool
  '-- Audit / Result Validator
         |
         v
PostgreSQL FORCE RLS + signed tenant-context verifier
~~~

Workload identity for Secret Manager access and Orchestrator-to-Broker mTLS are separate trust relationships. Secret Manager authentication does not authenticate an Orchestrator peer. Broker-side peer authorization remains mandatory.

## 3. Security invariants

1. Orchestrator workers never receive the Broker HMAC signing key or PostgreSQL runtime credential.
2. Only the Broker process may resolve the tenant-context signing key and database credential.
3. The PostgreSQL verifier key is provisioned through a separate database-owner/migration path. Runtime database roles cannot read or mutate its protected storage.
4. Runtime tenant context is transaction-local; cleanup and pool reset are mandatory.
5. PostgreSQL FORCE RLS and signed-context verification are preserved.
6. Missing, invalid, expired, revoked, ambiguous, or unavailable identity/secret material fails closed.
7. Network reachability is not authorization. Broker authorization binds authenticated peer identity to an explicit workload policy.
8. Provider-specific SDKs and configuration do not leak into the shared core.
9. Secret values, private keys, bearer tokens, and raw credentials never appear in logs, traces, test reports, or CI artifacts.
10. Every security-sensitive operation emits a sanitized, correlated audit event.

## 4. Shared interfaces

See [provider-neutral-contracts.md](provider-neutral-contracts.md): SecretProvider, WorkloadIdentityVerifier, WorkloadAuthorizer, and RotationCoordinator.

Adapters translate provider-native errors into stable domain outcomes. They must not silently downgrade authentication or return stale material after hard revocation/expiry.

## 5. Environment decision records

| Environment | Decision record | Current status |
|---|---|---|
| AWS | [ADR-SEC-AWS-001](adr-aws.md) | Proposed; runtime/provider selection pending |
| Azure | [ADR-SEC-AZURE-001](adr-azure.md) | Proposed; runtime/provider selection pending |
| Self-hosted | [ADR-SEC-SELFHOSTED-001](adr-selfhosted.md) | Proposed; runtime/provider selection pending |

Each ADR must be completed and approved independently. Approval of one environment does not authorize the other adapters.

## 6. Security E2E verification

The mandatory matrix is in [security-e2e-verification.md](security-e2e-verification.md). It covers identity rejection, secret access denial/outage, key and certificate rotation, Orchestrator secret isolation, tenant isolation, context cleanup, pool reset, and sanitized evidence.

## 7. Implementation sequence

1. Approve runtime/topology and trust-boundary details in each environment ADR.
2. Approve least-privilege identity-to-secret access policies and certificate issuance/validation rules.
3. Implement provider-neutral contracts and deterministic local test doubles.
4. Implement one environment adapter at a time behind the contracts.
5. Run adapter contract tests, negative tests, and environment-specific production-like E2E tests.
6. Attach sanitized JUnit and security/rotation evidence.
7. Complete independent security review before production acceptance.

## 8. Explicit non-goals

- No production readiness claim.
- No provider SDK or runtime selection by assumption.
- No direct changes to main.
- No merge of PR #27 or PR #28 as part of this architecture baseline.
- No weakening of FORCE RLS, signed tenant context, or Broker key isolation.
