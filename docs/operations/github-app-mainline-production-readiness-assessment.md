# GitHub App — Mainline Production Readiness Assessment

**Status:** NOT ESTABLISHED / NOT APPROVED  
**Baseline:** `f06a4f59e3fe986308d1097dbd411e706b8a3952`  
**Policy:** Fail closed; this document grants no deployment authorization.

## 1. Assessment boundary

This assessment starts from the merged mainline source and existing evidence plan. It separates source-level observations and CI evidence from live App installation, deployed runtime, operational, security, and owner-approval evidence.

No production credentials, private keys, JWTs, installation tokens, or raw authorization headers may be committed or pasted into chat. Store secret material only in an approved secret manager or protected environment.

## 2. Production control status

| Control | Evidence required | Current status |
|---|---|---|
| PR-01 | App ownership, installation, organization/repository scope, owner approval | NOT EVIDENCED |
| PR-02 | Permission inventory and endpoint-to-permission matrix | NOT EVIDENCED |
| PR-03 | Managed private-key reference, rotation/revocation test, access policy | NOT EVIDENCED |
| PR-04 | Live non-production token exchange, expiry/revocation/cache isolation | NOT EVIDENCED |
| PR-05 | Deployed IPL policy version, allow/deny and outage evidence | NOT EVIDENCED |
| PR-06 | Gateway network-egress enforcement and bypass tests | NOT EVIDENCED |
| PR-07 | Endpoint/verb/resource authorization and negative tests | NOT EVIDENCED |
| PR-08 | Durable, access-controlled, tamper-evident audit and recovery | NOT EVIDENCED |
| PR-09 | TLS/egress/runtime identity, patching, SBOM and vulnerability scan | NOT EVIDENCED |
| PR-10 | Rate-limit handling, retries, SLOs, alerts, incident/rollback runbooks | NOT EVIDENCED |
| PR-11 | Recovery and continuity exercise | NOT EVIDENCED |
| PR-12 | Approved production change ticket and two-person authorization | NOT EVIDENCED |
| PR-13 | Live non-production GitHub App end-to-end acceptance | NOT EVIDENCED |
| PR-14 | Privacy, data-flow, retention, and compliance review | NOT EVIDENCED |

## 3. Source-level observations requiring independent validation

- The reference adapter uses dependency-injected policy, transport, and audit interfaces; the included `MemoryAuditSink` is test-only.
- The source does not itself prove that all process/network egress is forced through the Gateway. Production network policy must make bypass impossible and provide test evidence.
- HTTPS URL validation alone does not prove an approved GitHub API host allowlist, DNS controls, or egress restriction.
- The existing tests and CI validate a reference implementation; they do not demonstrate a live GitHub App installation or production deployment.

These observations are not a substitute for a penetration test, independent security review, or production runtime evidence.

## 4. Required accountable approvals

Five distinct accountable identities are required for the release candidate:

1. Application Security owner.
2. IPL / Governance owner.
3. Platform / SRE owner.
4. GitHub App / Organization owner.
5. Business / Service owner.

Each approval must bind to the same release identifier and candidate commit, include timestamp and evidence reference, and be recorded outside secret-bearing configuration. The implementation author cannot self-approve.

## 5. Release decision

Production readiness may become READY only after:

- Independent Acceptance is recorded for the exact candidate.
- All PR-01 through PR-14 controls have verified evidence with SHA-256, verifier, timestamp, and candidate binding.
- All five distinct owner sign-offs approve the same release.
- Critical/high findings are resolved or formally risk-accepted by authorized owners.
- Deployment, monitoring, rollback, incident response, and recovery are approved and exercised.

**Current result: NOT ESTABLISHED / NOT APPROVED.** No production deployment is authorized by this assessment.
