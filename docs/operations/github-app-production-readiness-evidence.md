# GitHub App — Production Readiness Evidence Plan

**Status:** NOT ESTABLISHED  
**Target:** GitHub App Authentication & Governed API Execution  
**PR:** #12  
**Policy:** Fail closed; no production deployment approval is implied.

## 1. Purpose

This plan separates production operational readiness from architecture specification, reference implementation, unit tests, and independent code acceptance. Production readiness requires evidence from the actual target GitHub App installation, production-like runtime, security controls, and accountable operational owners.

Never store private keys, JWTs, installation tokens, client secrets, or raw authorization headers in this repository. Use protected GitHub Environments or an approved external secret manager. Record only secret references and non-sensitive evidence metadata.

## 2. Required evidence matrix

Each control requires a durable evidence reference, SHA-256 digest, verifier identity, verification timestamp, and the exact candidate commit or release identifier to which the evidence applies.

| Control | Required evidence | Current status |
|---|---|---|
| PR-01 App ownership and installation | App owner, approved installation, installation ID reference, organization/repository scope, owner approval | NOT EVIDENCED |
| PR-02 Permission minimization | App permission inventory, repository selection, endpoint-to-permission matrix, negative authorization tests | NOT EVIDENCED |
| PR-03 Secret lifecycle | Managed private-key reference, access policy, rotation/revocation runbook, rotation test, break-glass controls | NOT EVIDENCED |
| PR-04 JWT/token lifecycle | Live non-production token exchange, expiry handling, cache scope isolation, revocation/401 recovery evidence | NOT EVIDENCED |
| PR-05 IPL policy integration | Deployed policy engine configuration, policy version/hash, allow/deny test evidence, policy outage behavior | NOT EVIDENCED |
| PR-06 Gateway enforcement | Network-egress architecture, proof all GitHub calls use gateway, bypass/negative test evidence | NOT EVIDENCED |
| PR-07 API authorization | Endpoint/verb/resource matrix, least-privilege tests, unauthorized repository and permission-denial evidence | NOT EVIDENCED |
| PR-08 Audit persistence | Durable audit backend, access controls, retention, integrity/tamper controls, credential-redaction tests, restore/export evidence | NOT EVIDENCED |
| PR-09 Network and runtime security | TLS verification, egress restrictions, runtime identity, patching, dependency/SBOM and vulnerability scan | NOT EVIDENCED |
| PR-10 Reliability and operations | Rate-limit/backoff, retry/idempotency policy, alerting, SLOs, dashboards, incident and rollback runbooks | NOT EVIDENCED |
| PR-11 Recovery and continuity | Secret recovery, audit recovery, service restore exercise, failure-mode test, rollback evidence | NOT EVIDENCED |
| PR-12 Production change authorization | Security owner, platform owner, service owner, change ticket, two-person approval, deployment window | NOT EVIDENCED |
| PR-13 Live acceptance | Non-production GitHub App end-to-end test with real App installation; production-equivalent config evidence; no production secrets in CI | NOT EVIDENCED |
| PR-14 Privacy and compliance | Data-flow review, audit data classification, retention/legal basis, log/trace minimization | NOT EVIDENCED |

## 3. Required runtime proof

The current Python adapter uses an injected `IPLPolicy`, `Transport`, and `AuditSink`; its `MemoryAuditSink` is test-only. Production readiness therefore requires replacing these interfaces with approved, deployed integrations and demonstrating:

1. IPL policy decision and Gateway enforcement are mandatory for token exchange and every GitHub API request.
2. No alternate HTTP client or direct network path can bypass the Gateway.
3. Denial and governance unavailability produce no outbound request.
4. App JWT and installation token expiry, revocation, and permission changes are handled safely.
5. Token caches are installation- and scope-bound and are invalidated safely.
6. Audit records are durable, access-controlled, tamper-evident, and credential-free.
7. GitHub API rate limits, secondary limits, transient errors, and permission failures have bounded handling.
8. Operational alerting, incident response, recovery, and rollback have been exercised.

## 4. Evidence record format

The canonical machine-readable evidence manifest is:

`evidence/github-app-release-evidence.json`

For each control, record:
- `evidence_id` and `control_id`.
- `uri` pointing to an approved non-secret artifact, run, report, or change record.
- `sha256` of the evidence artifact where applicable.
- `verified_by` and `verified_at`.
- `commit_sha` or release identifier covered by the evidence.

Do not insert secret values or sensitive configuration into evidence metadata.

## 5. Required sign-offs

Production approval requires distinct accountable owners:
- Independent application security reviewer.
- IPL / governance owner.
- Platform / SRE owner.
- GitHub App / organization owner.
- Business or service owner.

Record each sign-off with identity, role, decision, timestamp, evidence reference, and release identifier. The implementation author cannot substitute for these approvals.

## 6. Release decision

The production release gate is satisfied only when:
- Independent Acceptance is `ACCEPTED` for the exact candidate commit.
- All PR-01 through PR-14 controls have verified evidence.
- All required owners have approved the same release candidate.
- No unresolved critical/high security findings remain, unless an explicitly authorized risk acceptance is attached.
- A controlled deployment and rollback plan is approved.

Until then, status remains **NOT ESTABLISHED / NOT APPROVED**. CI PASS and independent code review alone do not establish production readiness.
