# Gate 1 — Test Traceability Matrix

- **Status:** Draft — reconstructed specification baseline recorded; implementation tests not run
- **Version:** 0.1.0
- **Source:** Reconstructed and completed `Gate 1 Identity Governance Test Specification.md` v1.0.0; nine visible source cases preserved and additional governance tests explicitly marked as reconstructed
- **Architecture baseline:** ADR-001 and COMPONENT-SPECIFICATION.md
- **Execution status:** Not run by this documentation-only change

## 1. Source integrity note

The Library source supplied for restoration contained an HTML comment placeholder, two visible token-expiry/audit requirements, and nine test cases. The missing prose was not recoverable from that source. The completed v1.0.0 specification preserves all nine visible scenarios and reconstructs the missing normative requirements from the Gate 1 architecture decisions and the four-module direction. Reconstructed requirements are explicitly distinguished from verbatim source content.

## 2. Source test-case mapping

| Test Case ID | Module | Source scenario | Input / condition | Expected result from source | Proposed test layer | Status |
|---|---|---|---|---|---|---|
| TC-G1-01 | G1-M01 | Valid GitHub App Identity Resolution | `ghs_` token + valid App Installation | `actor_type=Bot`, login `<app>[bot]`; must not call `/user` API | Unit + mocked GitHub contract | Specified; not run |
| TC-G1-02 | G1-M01 | Valid Fine-grained PAT Resolution | `github_pat_` token + valid User | `actor_type=User`, login `<username>` | Unit + mocked GitHub contract | Specified; not run |
| TC-G1-03 | G1-M01 | Invalid / Revoked Token | Expired/invalid token; `401 Bad credentials` | Fail with G1-M01 error | Unit + mocked GitHub contract | Specified; not run |
| TC-G1-04 | G1-M02 | Classic PAT Policy Violation | `ghp_` token; `allow_classic_pat=False` | Fail with G1-M02 error (Blocked) | Policy unit test | Specified; not run |
| TC-G1-05 | G1-M02 | Over-privileged Scope Detection | `delete_repo` or `admin:org` scope | Fail with G1-M02 error | Policy unit test | Specified; not run |
| TC-G1-06 | G1-M02 | Unauthorized Repository Access | PAT scoped to repo-A; target repo-B | Fail with G1-M02 resource-scope reason | Resource-scope contract test | Specified; not run |
| TC-G1-07 | G1-M02 | Authorized Repository Access | App installed on repo-A; target repo-A | Pass G1-M02 resource-scope check | Resource-scope contract test | Specified; not run |
| TC-G1-08 | G1-M03 | Non-expiring Token Rejection | Missing `GitHub-Authentication-Token-Expiration` header | Fail with G1-M03 error | Lifecycle unit + mocked header test | Specified; not run |
| TC-G1-09 | G1-M03 | Near-Expiry Warning & Audit | Token expires in 3 days; threshold less than 7 days | Pass with warning and create Audit Log entry | Lifecycle + audit contract test | Specified; not run |

## 3. Existing repository test evidence inspected in WP0

| Existing path | Observed coverage | Relationship to Gate 1 | Limitation |
|---|---|---|---|
| `tests/test_git_credential_helper.py` | Git credential input parsing, HTTPS GitHub remote validation, scope mismatch before provider call, no password accepted from Git input, store/erase no-op, invalid token payload handling | Supports input/resource-boundary and secret-handling controls | Does not implement or verify TC-G1-01 through TC-G1-09 as a complete suite |
| `integrations/github/endpoint_validator.py` | Exact endpoint registry and contract validation | Supports registered-operation enforcement | No Gate 1 identity or lifecycle test coverage shown by this source inspection |
| `integrations/github/credential_provider.py` | Credential metadata/evidence policy and post-policy secret resolution | Supports credential evidence and repository-scope checks | Evidence provenance is supplied to the provider; this module does not itself authenticate the evidence source |

The WP0 audit did not run the repository's full test suite. No test pass is claimed.

## 4. Required negative and boundary tests to add

These are architecture-derived negative, boundary, and approval requirements. They are not represented as cases present in the incomplete source matrix; the completed specification assigns detailed IDs TC-G1-10 through TC-G1-30:

| Proposed ID | Requirement | Expected result |
|---|---|---|
| G1-NEG-01 | Caller supplies forged `X-IPL-Credential-Principal` while verified context is absent | DENY; do not construct a principal from the header |
| G1-NEG-02 | Verified principal issuer or audience is wrong | DENY |
| G1-NEG-03 | Authentication evidence is stale or expired | DENY |
| G1-NEG-04 | Principal is verified but not authorized for target owner/repository | DENY |
| G1-NEG-05 | Credential metadata claims a scope that verified evidence does not support | DENY |
| G1-NEG-06 | Unknown credential type, permission, or endpoint contract | DENY |
| G1-NEG-07 | IPL returns DENY or ESCALATE | Assert secret resolver and GitHub executor are not called |
| G1-NEG-08 | IPL returns MODIFY | Require narrowed request reconstruction and complete re-evaluation |
| G1-NEG-09 | Token expiry header is malformed or cannot be parsed | DENY |
| G1-NEG-10 | Near-expiry threshold boundary is exactly seven days | Verify the explicitly selected inclusive/exclusive policy boundary |
| G1-NEG-11 | GitHub response reports a different repository identity | Reject response; do not advance state |
| G1-NEG-12 | Audit evidence contains token/private-key material | Fail serialization/evidence validation |\n| G1-NEG-13 | Approval-gated operation has no approval evidence | DENY / pending approval; executor not called |\n| G1-NEG-14 | Approval is expired, revoked, malformed, or rejected | DENY |\n| G1-NEG-15 | Approver lacks authority for target repository/operation | DENY |\n| G1-NEG-16 | Approval is bound to another request digest or target | DENY |\n| G1-NEG-17 | Approval identifier is replayed | DENY and audit replay event |\n| G1-NEG-18 | Request changes after approval | Invalidate approval; require re-approval |\n| G1-NEG-19 | Non-approval-gated read-only operation | No HITL requirement; other gates still apply |

## 5. Requirement-to-evidence traceability

| Requirement | Component / contract | Source test | Evidence expected |
|---|---|---|---|
| Principal from verified context only | ADR-001 §2.2; DECISION-CONTRACT §4 | Not visible in supplied matrix | Verifier unit tests + forged-header negative test |
| App/User actor resolution | COMPONENT-SPECIFICATION G1-M01 | TC-G1-01, TC-G1-02 | Mocked verification result and actor assertion |
| Invalid/revoked credential denied | G1-M01 | TC-G1-03 | Sanitized G1-M01 denial |
| Classic PAT disabled | G1-M02 | TC-G1-04 | Policy decision and reason code |
| Excessive scope denied | G1-M02 | TC-G1-05 | Permission-evidence test result |
| Exact repository binding | G1-M02 | TC-G1-06, TC-G1-07 | Owner/repository match evidence |
| Expiry required | G1-M03 | TC-G1-08 | Parsed expiry evidence or denial |
| Near-expiry warning and audit | G1-M03 | TC-G1-09 | Warning decision plus non-secret audit record |\n| Approval authority and evidence binding | G1-M04 | TC-G1-19 through TC-G1-25 | Trusted approver identity, request-bound approval evidence, expiry/replay outcome |
| No resolution before IPL ALLOW | ADR-001 §2.3; DECISION-CONTRACT §6 | Additional negative tests | Instrumented resolver/executor call counts |
| Response validation before state advance | DECISION-CONTRACT §7 | Additional negative tests | Response-validation result and blocked transition |

## 6. Exit criteria

Gate 1 is not ready for implementation acceptance until:

- [x] A completed Gate 1 specification baseline is versioned; missing source prose is transparently identified as reconstructed rather than verbatim recovered.
- [ ] Every requirement has a stable ID and an explicit positive/negative test.
- [ ] The trusted authentication-context verifier and evidence provenance are specified.
- [ ] Credential type, permission, repository scope, and token-expiry evidence sources are defined.
- [ ] IPL/Gateway ordering is proven with instrumented tests.
- [ ] Tests cover all four Gate 1 modules and relevant failure boundaries.
- [ ] JUnit and verification evidence are bound to the exact tested commit and workflow run.
- [ ] Full regression passes or pre-existing failures are documented.

**Current conclusion:** the nine visible source cases are retained in the completed specification and mapped to four modules: Identity Validation (G1-M01), PAT Access Restriction (G1-M02, including repository scope), PAT Lifecycle Governance (G1-M03), and Approval Governance (G1-M04). The added approval and negative/boundary cases are reconstructed requirements, not recovered source cases. Existing inspected tests provide partial adjacent coverage only. No Gate 1 test execution or full-regression result is claimed by this documentation-only change.
