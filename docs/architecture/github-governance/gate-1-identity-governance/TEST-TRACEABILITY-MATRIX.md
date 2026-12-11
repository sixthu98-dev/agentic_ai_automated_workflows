# Gate 1 — Test Traceability Matrix

- **Status:** Draft — consolidated canonical mapping; runtime tests not run
- **Version:** 1.0.0
- **Canonical source:** CANONICAL-MODULE-MAP.md
- **Normative specification:** Gate 1 Identity Governance Test Specification.md
- **Execution status:** NOT_RUN — documentation-only consolidation

## 1. Source integrity and migration policy

The original source supplied for restoration contained a placeholder, two visible token-lifecycle/audit requirements and nine test cases. The missing prose could not be recovered verbatim. TC-G1-01 through TC-G1-09 are preserved as source-visible scenarios; additional controls are explicitly reconstructed. Test IDs are retained while their module assignment is normalized against the canonical map.

## 2. Source-preserved test cases

| Test ID | Canonical module/control | Scenario | Expected result | Test layer | Status |
|---|---|---|---|---|---|
| TC-G1-01 | G1-M01 | Valid GitHub App identity resolution | Verified BOT actor and canonical App bot login; no user identity substitution | Unit + mocked GitHub contract | Specified; NOT_RUN |
| TC-G1-02 | G1-M01 | Valid Fine-grained PAT identity resolution | Verified USER actor and canonical username | Unit + mocked GitHub contract | Specified; NOT_RUN |
| TC-G1-03 | G1-M01 | Invalid/revoked credential | Deny on GitHub invalid-credential response; no guessed identity | Unit + mocked GitHub contract | Specified; NOT_RUN |
| TC-G1-04 | G1-M02 | Classic PAT policy violation | Deny when GitHub Enterprise or IPL policy blocks Classic PAT use; record each applicable domain separately | Policy unit + adapter contract | Specified; NOT_RUN |
| TC-G1-05 | G1-M02 | Prohibited PAT permission | Deny prohibited PAT permission under approved policy | Policy unit | Specified; NOT_RUN |
| TC-G1-06 | G1-C01 | Unauthorized repository access | Deny PAT scoped to repo-A when target is repo-B | Resource-scope contract | Specified; NOT_RUN |
| TC-G1-07 | G1-C01 | Authorized App repository access | Pass scope check only when installation selection includes exact repo-A and operation permission is granted | Resource-scope contract | Specified; NOT_RUN |
| TC-G1-08 | G1-M03 | Missing PAT expiry evidence | Deny when PAT expiry evidence is mandatory and absent | Lifecycle unit + mocked response | Specified; NOT_RUN |
| TC-G1-09 | G1-M03 | Near-expiry PAT warning/audit | Emit warning and non-secret audit at 3 days remaining; continue only if all other controls pass | Lifecycle + audit contract | Specified; NOT_RUN |

## 3. Reconstructed negative, boundary and approval tests

These requirements were added because the supplied source text was incomplete. They are normative proposed coverage, not verbatim recovered source cases.

| Test ID | Module/control | Scenario | Expected result | Evidence |
|---|---|---|---|---|
| TC-G1-10 | G1-M01 | Caller forges X-IPL-Credential-Principal while verified context is absent | DENY; never construct principal from caller input; resolver/executor = 0 | Sanitized identity denial + call counts |
| TC-G1-11 | G1-M01 | Wrong issuer, audience, signature, subject binding or stale context | DENY | Verifier result + reason code |
| TC-G1-12 | G1-M01 | Caller principal conflicts with verified principal | Verified principal remains authoritative; ignore assertion and record safe security evidence | Verified principal reference + warning/audit |
| TC-G1-13 | G1-C01 | Unknown credential type or unverifiable permission evidence | DENY | Credential/resource evidence |
| TC-G1-14 | G1-C01 | Credential permission does not cover registered operation | DENY before resolution | Operation-permission decision |
| TC-G1-15 | G1-C01 | Repository ID and owner/full-name do not identify the same repository | DENY; no state advance | Canonical resource comparison |
| TC-G1-16 | G1-M03 | PAT expiry malformed, timezone-ambiguous or already expired | DENY | Parsed/normalized expiry result |
| TC-G1-17 | G1-M03 | PAT expiry exactly seven days away | No less-than-seven-days warning under exclusive threshold | Boundary assertion |
| TC-G1-18 | G1-M03 | Mandatory lifecycle audit persistence fails | DENY protected operation | Audit sink failure + resolver/executor = 0 |
| TC-G1-19 | G1-M04 | GitHub Fine-grained PAT approval required but missing/pending | DENY/pending; executor not called | GitHub approval state |
| TC-G1-20 | G1-M04 | GitHub PAT approval rejected, expired or unverifiable | DENY | External approval evidence |
| TC-G1-21 | G1-M04 | IPL approval-gated operation has no approval evidence | ESCALATE/pending; executor not called | IPL approval requirement |
| TC-G1-22 | G1-M04 | Approver identity valid but authority insufficient | DENY | Verified approver/authority result |
| TC-G1-23 | G1-M04 | Approval bound to another repository, operation, requester or request digest | DENY | Approval binding comparison |
| TC-G1-24 | G1-M04 | Consumed approval identifier replayed | DENY and emit replay audit event | Replay result |
| TC-G1-25 | G1-M04 | Material request change after approval | Invalidate prior approval; require re-approval | Old/new request digest comparison |
| TC-G1-26 | Cross-module | Final IPL/Gateway decision is DENY or ESCALATE | Resolver=0; executor=0 | Instrumented collaborator call counts |
| TC-G1-27 | Cross-module | IPL returns MODIFY | Rebuild narrowed request and re-run every applicable check; original request executor=0 | Original/modified request digests |
| TC-G1-28 | Cross-module | GitHub response identifies another owner/repository | Reject result; no success report or state advance | Response-validation evidence |
| TC-G1-29 | Cross-module | Audit/evidence payload contains token/private-key/auth-header material | Reject serialization; no secret in artifacts | Secret-leak scan report |
| TC-G1-30 | Cross-module | Executor invoked without correlated explicit IPL/Gateway ALLOW | DENY at gateway boundary; executor call count=0 | Decision correlation + call count |

## 4. Requirement-to-evidence traceability

| Requirement ID | Module/control | Policy domain | Test IDs | Required evidence |
|---|---|---|---|---|
| G1-M01-REQ-01..08 | G1-M01 | IPL_INTERNAL + GITHUB_ENTERPRISE identity evidence | TC-G1-01..03, TC-G1-10..12 | Verified principal reference, verifier ID, issuer/audience/freshness, reason code |
| G1-M02-REQ-01..06 | G1-M02 | GITHUB_ENTERPRISE + IPL_INTERNAL | TC-G1-04..05 plus Enterprise policy boundary tests | External PAT policy snapshot/API result and separate IPL PAT decision |
| G1-C01-REQ-01..08 | G1-C01 | CROSS_CUTTING | TC-G1-06..07, TC-G1-13..15 | Credential type, permission provenance, repository ID/full-name match, installation repository selection |
| G1-M03-REQ-01..08 | G1-M03 | GITHUB_ENTERPRISE + IPL_INTERNAL | TC-G1-08..09, TC-G1-16..18 | PAT expiry source, normalized expiry, IPL lifecycle result, non-secret audit reference |
| G1-M04-REQ-01..10 | G1-M04 | GITHUB_ENTERPRISE + IPL_INTERNAL | TC-G1-19..25 | GitHub PAT approval state, trusted approver identity/authority, request-bound approval evidence |
| CROSS-REQ-01..05 | Cross-module | IPL_INTERNAL + CROSS_CUTTING | TC-G1-26..30 | IPL decision, gateway decision, resolver/executor call counts, response validation, evidence scan |

## 5. CI and artifact mapping

The following are proposed implementation targets, not claims that these tests/jobs already exist:

| Module/control | Proposed test file | Proposed focused CI check | JUnit artifact |
|---|---|---|---|
| G1-M01 | tests/gate1/test_identity_validation.py | gate1_identity_validation | gate1/identity-validation/junit.xml |
| G1-M02 | tests/gate1/test_pat_access_restriction.py | gate1_pat_access_restriction | gate1/pat-access-restriction/junit.xml |
| G1-M03 | tests/gate1/test_pat_lifecycle_governance.py | gate1_pat_lifecycle_governance | gate1/pat-lifecycle/junit.xml |
| G1-M04 | tests/gate1/test_approval_governance.py | gate1_approval_governance | gate1/approval-governance/junit.xml |
| G1-C01 | tests/gate1/test_credential_resource_scope.py | gate1_credential_resource_scope | gate1/credential-resource-scope/junit.xml |

Required aggregate outputs:
- gate1/gate1-summary.json
- gate1/verification-report.json
- Module-specific verification-report.json
- JUnit XML from actual executed tests
- SHA-256 digest for each artifact and evidence manifest

Evidence MUST bind repository ID/full name, source commit SHA, workflow run ID and attempt, module/control ID, requirement IDs, test IDs, policy domain and version, trace ID, test counts, status, artifact path and digest. Tokens, private keys, installation tokens and authorization headers are prohibited.

## 6. Existing evidence boundary

The earlier PR #7 integration workflow runs verified generic governed CI and full regression for their recorded merge commit. Those runs did not execute the dedicated Gate 1 tests listed here. Therefore they are not Gate 1 runtime verification evidence. Every proposed Gate 1 test remains NOT_RUN until implementation and a matching workflow run exist.

## 7. Exit criteria

- [ ] Canonical map and all dependent documents use the same module/control IDs.
- [ ] Every requirement has a test ID, expected result, stable reason code and evidence output.
- [ ] GitHub Enterprise and IPL internal policy evidence are distinct.
- [ ] PAT policy/lifecycle tests do not silently include GitHub App credential semantics.
- [ ] G1-C01 covers resource binding for both PAT and GitHub App credential types.
- [ ] JUnit and verification reports bind to the exact tested commit and workflow run.
- [ ] Focused module tests and full regression pass; unimplemented tests remain NOT_RUN.
- [ ] Independent review accepts the specification before runtime implementation acceptance.

**Current conclusion:** specification consolidation only. No Gate 1 runtime test pass or live Enterprise policy verification is claimed.
