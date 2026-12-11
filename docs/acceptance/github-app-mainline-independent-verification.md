# GitHub App — Mainline Independent Verification Protocol

**Status:** BLOCKED — independent reviewer decision not recorded  
**Baseline:** `main` at merge commit `f06a4f59e3fe986308d1097dbd411e706b8a3952`  
**Source:** PR #12, merged 2026-12-11  
**Policy:** Fail closed; no self-acceptance.

## 1. Purpose

This protocol establishes a separate verification track against the merged mainline baseline. It does not reinterpret PR #12 CI success or merge status as independent acceptance.

The reviewer must be a GitHub identity distinct from implementation author `sixthu98-dev`. The reviewer must inspect the exact baseline commit and record a formal decision, findings, evidence references, and timestamp. No reviewer identity or approval is pre-populated.

## 2. Verification scope

| ID | Area | Required independent evidence |
|---|---|---|
| MIA-01 | Baseline integrity | Confirm mainline commit, merge ancestry, and reviewed source tree. |
| MIA-02 | App identity / JWT | Inspect RS256 claims, issuer, expiry, key handling, and clock skew. |
| MIA-03 | Installation-token exchange | Verify the exchange is governed, installation-bound, least-privilege, and response-validated. |
| MIA-04 | Resource API boundary | Verify every outbound GitHub request is mediated by IPL and the Gateway; inspect bypass paths and host/path constraints. |
| MIA-05 | Fail-closed behavior | Verify unknown policy, DENY, malformed scope, and governance/audit failure cannot produce unauthorized network I/O. |
| MIA-06 | Token lifecycle | Verify expiry, cache scope, revocation, permission changes, and recovery behavior. |
| MIA-07 | Credential protection | Inspect logs, exceptions, test artifacts, and audit records for credential exposure. |
| MIA-08 | Audit durability | Verify durable storage, integrity, access control, retention, and failure semantics. |
| MIA-09 | Test and CI quality | Inspect test assertions, negative cases, exact-SHA evidence, workflow triggers, permissions, dependency pinning, and artifacts. |
| MIA-10 | Residual risk | Confirm reference implementation limitations and production controls are accurately represented. |

## 3. Preliminary inspection notes (not an acceptance decision)

The source inspection on the baseline identifies topics the independent reviewer must explicitly test:

- The adapter injects `IPLPolicy`, `Transport`, and `AuditSink`; the default included audit sink is explicitly test-only.
- The Gateway checks for an explicit `ALLOW` before its own call to the injected transport. Repository-wide/process-level egress restrictions and prevention of alternate direct network paths are not established by this source file alone.
- The API base URL is configurable and checked for HTTPS, but a production host allowlist and DNS/egress enforcement must be evidenced separately.
- Production evidence plan PR-01 through PR-14 remains unevidenced in the current manifest.

These are review prompts, not a complete security audit. The independent reviewer must verify them against the exact code and runtime deployment model.

## 4. Required decision record

The independent reviewer must provide:

- GitHub login and relevant review qualification.
- Exact reviewed commit SHA.
- Formal decision: `APPROVED`, `REQUEST_CHANGES`, or `COMMENT`.
- GitHub review URL / review identifier and UTC timestamp.
- Findings for MIA-01 through MIA-10, severity, disposition, and evidence links.
- Explicit statement that the reviewer is not the implementation author.

A reviewer approval must be attached to a reviewable PR whose head contains the exact reviewed baseline or a clearly identified descendant. Any code change after review requires re-review of the new candidate SHA.

## 5. Decision rules

- No independent approval is inferred from CI, merge status, or author-authored notes.
- Missing, mismatched, stale, or unverifiable evidence means `NOT_RECORDED`.
- Unresolved critical/high findings block acceptance unless a qualified independent authority documents an authorized risk disposition.
- The implementation author cannot create or sign the independent decision.

**Current result: NOT_RECORDED.** No independent reviewer decision has been supplied or fabricated.
