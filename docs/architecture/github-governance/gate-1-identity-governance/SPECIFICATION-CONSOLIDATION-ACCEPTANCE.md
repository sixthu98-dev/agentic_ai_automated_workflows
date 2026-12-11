# Gate 1 — Specification Consolidation Acceptance Criteria and Test Traceability Checklist

- **Document ID:** G1-SPEC-CONSOLIDATION-AC
- **Version:** 1.0.0
- **Status:** Proposed — Draft PR acceptance baseline
- **Parent:** CANONICAL-MODULE-MAP.md
- **Scope:** Cross-document consistency and implementation-readiness criteria for Gate 1
- **Change class:** Documentation/specification only; no runtime implementation

## 1. Acceptance objective

Consolidate Gate 1 into one canonical architecture contract so that Module IDs, Control IDs, Requirement IDs, Test IDs, Reason Codes, Policy Domains, CI Jobs, and Evidence Artifacts are deterministic and traceable.

This PR is accepted only as a documentation consolidation when the document checks below pass. It does not grant runtime implementation acceptance, merge authorization, GitHub Enterprise policy changes, credential creation, live API writes, or production activation.

## 2. Canonical identifiers

| Kind | Canonical identifier | Meaning |
|---|---|---|
| Primary module | G1-M01 | Identity Validation |
| Primary module | G1-M02 | PAT Access Restriction |
| Primary module | G1-M03 | PAT Lifecycle Governance |
| Primary module | G1-M04 | Approval Governance |
| Shared control | G1-C01 | Credential & Resource Scope Binding |
| Policy domain | GITHUB_ENTERPRISE | Externally enforced GitHub Enterprise policy/evidence |
| Policy domain | IPL_INTERNAL | IPL-owned policy, authorization, risk, and control |
| Policy domain | CROSS_CUTTING | Shared resource/evidence control where both domains contribute |

## 3. Acceptance criteria

### AC-01 — Single source of truth
- [ ] CANONICAL-MODULE-MAP.md defines the authoritative four-module map, G1-C01 shared control, policy ownership, test-ID allocation, and reason-code namespaces.
- [ ] Every dependent document links to the canonical map.
- [ ] No competing module map remains in any Gate 1 document.

### AC-02 — Four primary modules remain stable
- [ ] G1-M01 is Identity Validation.
- [ ] G1-M02 is PAT Access Restriction only.
- [ ] G1-M03 is PAT Lifecycle Governance.
- [ ] G1-M04 is Approval Governance.
- [ ] G1-C01 is a shared cross-cutting control, not a fifth primary module and not nested under G1-M02.

### AC-03 — PAT policy is separated from generic resource binding
- [ ] G1-M02 checks PAT-specific GitHub Enterprise access policy and IPL PAT-specific credential/permission policy.
- [ ] G1-C01 checks credential/resource binding across PAT and GitHub App credential types.
- [ ] App installation tokens are not described or tested as PATs.
- [ ] TC-G1-06 and TC-G1-07 are assigned to G1-C01 while retaining their stable test IDs.

### AC-04 — External and internal policy ownership are explicit
- [ ] GitHub Enterprise PAT access restrictions are recorded under GITHUB_ENTERPRISE.
- [ ] IPL credential allowlist, least privilege, operation risk, and final ALLOW/DENY/MODIFY/ESCALATE decisions are recorded under IPL_INTERNAL.
- [ ] GitHub policy success is not treated as IPL authorization.
- [ ] IPL policy success is not treated as proof of GitHub Enterprise configuration or API access.

### AC-05 — Credential-type evidence sources are correct
- [ ] PAT expiry is validated using the selected GitHub host/API's authoritative PAT expiry evidence and the IPL lifecycle policy.
- [ ] GitHub App installation-token expiry uses its token-specific expires_at evidence.
- [ ] PAT-only expiration headers are not required for App installation tokens.
- [ ] Missing or unverifiable type-appropriate lifecycle evidence fails closed where policy requires it.

### AC-06 — Approval controls are independent
- [ ] G1-M04 documents GitHub Fine-grained PAT approval separately from IPL operation approval.
- [ ] Classic PAT GitHub approval is NOT_APPLICABLE; access restriction remains applicable.
- [ ] IPL approval is required only for explicitly classified approval-gated operations.
- [ ] Approval evidence binds requester, approver, authority, operation, target, request digest, policy version, issue/expiry, and replay state.
- [ ] ESCALATE is not treated as approval or ALLOW.

### AC-07 — Reason codes are stable and attributable
- [ ] Every reason code has a unique string, owning module/control, policy domain, default outcome, and evidence requirement.
- [ ] External GitHub failures and IPL internal policy denials use distinguishable namespaces.
- [ ] Reason-code identifiers are used consistently in ADR, component specification, decision contract, test specification, and matrix.

### AC-08 — Identity trust boundary is enforceable
- [ ] X-IPL-Credential-Principal and equivalent caller-controlled assertions cannot establish the effective principal.
- [ ] Verified issuer, subject, audience, freshness, tenant/workload scope, and verifier provenance are required.
- [ ] Missing, stale, contradictory, or unverified context fails closed.
- [ ] Identity tests prove resolver/executor non-invocation on a rejected context.

### AC-09 — Test traceability is complete
- [ ] Every normative requirement maps to at least one test case.
- [ ] Every test case maps to one primary module or G1-C01/cross-module control.
- [ ] Every test records expected decision, stable reason code, policy domain, and required evidence.
- [ ] Source-preserved TC-G1-01..TC-G1-09 remain traceable; reconstructed cases are clearly labelled as reconstructed.

### AC-10 — Dedicated module test boundaries are specified

| Test boundary | Proposed test path | Module/control |
|---|---|---|
| Identity Validation | tests/gate1/test_identity_validation.py | G1-M01 |
| PAT Access Restriction | tests/gate1/test_pat_access_restriction.py | G1-M02 |
| PAT Lifecycle Governance | tests/gate1/test_pat_lifecycle_governance.py | G1-M03 |
| Approval Governance | tests/gate1/test_approval_governance.py | G1-M04 |
| Shared credential/resource scope | tests/gate1/test_credential_resource_scope.py | G1-C01 |

- [ ] Each module can be executed independently.
- [ ] Shared control tests do not get mislabeled as PAT Access Restriction tests.
- [ ] Cross-module tests verify ordering and no downstream calls on non-ALLOW.

### AC-11 — CI evidence is module-specific and commit-bound

Proposed evidence layout:
- artifacts/test-evidence/gate1/<module-or-control>/junit.xml
- artifacts/test-evidence/gate1/<module-or-control>/verification-report.json
- artifacts/test-evidence/gate1/gate1-summary.json

- [ ] Focused CI checks are separately visible for G1-M01, G1-M02, G1-M03, G1-M04, and G1-C01.
- [ ] JUnit is generated from actual test execution; no hand-authored PASS records.
- [ ] Evidence binds repository ID/full name, reviewed commit SHA, workflow run/attempt, module/control ID, requirement IDs, test IDs, policy domain/version, trace ID, test counts, results, and artifact SHA-256.
- [ ] Evidence contains no PAT, App private key, installation token, authorization header, or secret-store value.
- [ ] Missing, stale, mismatched, malformed, or unverifiable evidence is UNKNOWN/BLOCKED, never PASS.
- [ ] Existing generic CI PASS is not represented as proof that Gate 1 dedicated runtime tests passed.

### AC-12 — Cross-document synchronization
- [ ] ADR-001 uses the canonical module names and G1-C01 boundary.
- [ ] Component Specification uses identical definitions, responsibilities, and failure behavior.
- [ ] Decision Contract uses identical evaluation sequence, policy domains, and reason codes.
- [ ] Test Specification uses identical modules, requirements, and test assignments.
- [ ] Traceability Matrix uses identical IDs and clean Markdown tables.
- [ ] Release Gate document no longer refers to superseded PR #8 state as a pending PR.

### AC-13 — Scope and authorization remain bounded
- [ ] The PR changes specifications/documentation only.
- [ ] No runtime code, secrets, live GitHub settings, Enterprise provisioning, or production credentials are changed.
- [ ] main is untouched; PR remains stacked on the PR #6 feature branch.
- [ ] Specification acceptance, runtime implementation acceptance, merge authorization, and production activation remain separate decisions.

## 4. Test traceability checklist

| Requirement ID | Module/control | Verification focus | Minimum test IDs | Evidence output |
|---|---|---|---|---|
| G1-M01-REQ-01..08 | G1-M01 | Verified principal, issuer/audience/freshness, App/User resolution, caller-header spoofing | TC-G1-01..03, TC-G1-10..12 | Identity JUnit + verifier evidence |
| G1-M02-REQ-01..06 | G1-M02 | Enterprise PAT access restriction, IPL PAT policy, excessive PAT permission | TC-G1-04..05 + reconstructed Enterprise policy tests | PAT access JUnit + external/internal decision records |
| G1-C01-REQ-01..08 | G1-C01 | Credential type, permission grants, exact owner/repository/ID, App installation selection | TC-G1-06..07, TC-G1-13..15 | Resource-scope JUnit + verified resource evidence |
| G1-M03-REQ-01..08 | G1-M03 | PAT expiry, IPL maximum age, malformed/expired/boundary, audit | TC-G1-08..09, TC-G1-16..18 | Lifecycle JUnit + non-secret audit evidence |
| G1-M04-REQ-01..10 | G1-M04 | GitHub PAT approval, IPL operation approval, authority, binding, expiry, replay | TC-G1-19..25 + external PAT approval contract cases | Approval JUnit + approval decision references |
| CROSS-REQ-01..05 | Cross-module | IPL/Gateway ordering, MODIFY revalidation, response validation, secret minimization | TC-G1-26..30 | Gateway call-count tests + evidence-integrity report |

## 5. Required implementation test outcomes

- DENY or ESCALATE: secret resolver call count = 0; GitHub executor call count = 0.
- Missing/malformed IPL decision: resolver and executor call count = 0.
- MODIFY: original request executor call count = 0; modified request must restart complete validation.
- Wrong response resource: no success result and no state advancement.
- Approval mismatch/replay: executor call count = 0.
- Near-expiry PAT warning: warning and audit evidence present; proceed only if every other applicable control passes.
- Audit persistence failure: protected action fails closed where the audit policy is mandatory.

## 6. Gate state definitions

| State | Meaning |
|---|---|
| PASS | Required evidence was generated, verified, and reviewed for the exact commit. |
| FAIL | A required assertion failed. |
| NOT_RUN | Test or implementation does not exist or has not been executed. |
| UNKNOWN | Evidence is missing, stale, malformed, or unverifiable. |
| BLOCKED | A prerequisite is not satisfied. |
| NOT_APPLICABLE | Policy scope excludes the test, with documented rationale. |

UNKNOWN, NOT_RUN, and BLOCKED are never equivalent to PASS.

## 7. Current status

This is a specification-only acceptance baseline. The existing CI runs associated with the earlier documentation integration did not execute these dedicated Gate 1 test modules. No Gate 1 runtime test pass, live GitHub Enterprise policy verification, or runtime implementation acceptance is claimed.
