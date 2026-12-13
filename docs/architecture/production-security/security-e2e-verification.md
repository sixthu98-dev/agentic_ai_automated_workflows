# Production Secret and Workload Identity Security E2E Verification

**Status:** Required acceptance matrix — tests are not implemented by this document  
**Applies to:** AWS, Azure, Self-hosted  
**Related:** Issue #29; [architecture overview](README.md)

## 1. Test layers

1. Contract tests: provider adapter behavior against provider-neutral interfaces.
2. Adapter integration tests: real isolated provider account/tenant and test-only identities.
3. mTLS tests: actual Orchestrator-to-Broker TLS handshake and Broker authorization.
4. Broker-to-PostgreSQL tests: signed tenant context, FORCE RLS, cleanup, and pool reset.
5. Operational tests: rotation, revocation, outage, recovery, and audit.
6. Regression tests: existing application and database suites.

Mocks may support unit tests but do not replace provider-backed and production-like identity E2E acceptance.

## 2. Mandatory positive and negative cases

| ID | Scenario | Expected result |
|---|---|---|
| SEC-001 | Broker workload identity obtains approved secret | Allow; audit sanitized metadata |
| SEC-002 | Orchestrator requests Broker HMAC key | Deny; no secret material returned |
| SEC-003 | Orchestrator requests PostgreSQL credential | Deny; no secret material returned |
| SEC-004 | Unrecognized workload connects to Broker | Reject before privileged operation |
| SEC-005 | Valid chain, expected SAN/URI and authorized workload | Allow mTLS and broker action |
| SEC-006 | Wrong SAN/URI, trust domain, issuer, or audience | Reject |
| SEC-007 | Missing, malformed, expired, or untrusted certificate | Reject |
| SEC-008 | Revoked certificate or identity | Reject; no downgrade |
| SEC-009 | Secret Manager denies access | Fail closed; no fallback credential |
| SEC-010 | Secret Manager unavailable or times out | Fail closed for secret-dependent operation |
| SEC-011 | Secret version missing, expired, or revoked | Reject; never silently use stale version |
| SEC-012 | New HMAC key staged and overlap enabled | New signatures use active version; verifier accepts approved overlap only |
| SEC-013 | Old HMAC key retired | Old version rejected |
| SEC-014 | Rotation partially fails | No unsafe activation; previous valid state remains or service fails closed |
| SEC-015 | Runtime DB role reads/modifies PostgreSQL verifier key | Denied |
| SEC-016 | Forged tenant context or mutable tenant GUC | Denied by signed verifier/FORCE RLS |
| SEC-017 | Cross-tenant read/write | No data disclosure or mutation |
| SEC-018 | Transaction ends and pooled connection is reused | Tenant context absent; pool reset verified |
| SEC-019 | Broker restarts during rotation | Restores approved active/overlap versions; fails closed if ambiguous |
| SEC-020 | Audit and CI evidence inspection | No secrets, tokens, private keys, or sensitive provider payloads |

## 3. Environment-specific coverage

### AWS

- Test selected runtime identity (for example ECS task role or EKS Pod Identity) against a real isolated AWS secret backend.
- Prove exact IAM resource/action scope; test wrong role/account and denied KMS/Secrets Manager operations.
- Test identity-token expiry and service/network outage behavior.

### Azure

- Test selected Entra Workload ID or Managed Identity binding against an isolated Key Vault.
- Prove exact data-plane role scope and tenant/subscription boundaries.
- Test wrong workload binding, wrong audience/tenant, denied Key Vault access, and service outage.

### Self-hosted

- Test approved Vault auth method and exact policy/path scope.
- Test SPIFFE/SPIRE workload attestation, trust domain, URI SAN, SVID expiry/renewal, and trust-bundle rollover.
- Test Vault HA failover/outage and SPIRE control-plane/trust-bundle unavailability.

## 4. Evidence requirements

- JUnit XML for executable tests.
- Sanitized environment-specific report with scenario IDs and pass/fail outcomes.
- Rotation report showing key IDs/versions and state transitions only; never key values.
- Certificate validation report showing fingerprints/identity claims only; never private keys.
- Secret access policy snapshots with identifiers redacted as required.
- Trace IDs linking Orchestrator, Broker, Secret Manager, and PostgreSQL events.
- CI job summary and artifact retention metadata.

## 5. Acceptance gates

An environment is accepted independently only when its ADR is approved; real-backend adapter tests pass; mTLS validation and Broker authorization pass; Orchestrator secret-isolation passes; rotation/overlap/retirement/revocation/outage/recovery pass; PostgreSQL FORCE RLS, signed-context verification, transaction-local cleanup, and pool reset regressions pass; evidence is sanitized and reviewable; and independent security review approves trust boundaries and recovery.

Passing one environment suite does not qualify the other two.
