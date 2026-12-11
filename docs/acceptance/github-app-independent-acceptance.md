# GitHub App Architecture — Independent Acceptance Protocol

**Status:** OPEN — independent acceptance not recorded  
**Target PR:** #12  
**Implementation branch:** `feat/github-app-governed-api-20261211`

## 1. Purpose and independence

This protocol defines the evidence required for an independent reviewer to accept the GitHub App Authentication & Governed API Execution implementation.

The implementation author MUST NOT issue the independent ACCEPT decision for their own work. The reviewer must use a distinct GitHub identity and must review the exact commit SHA recorded in the evidence manifest. A successful CI run, an author-authored checklist, or a draft PR is not an independent acceptance.

## 2. Required reviewer qualifications

The reviewer should have demonstrable competence in:
- GitHub App authentication, JWT signing, installation tokens, and permission boundaries.
- Application security, secret handling, and least-privilege authorization.
- IPL policy enforcement and Tool Governance Gateway integration.
- Python runtime review, test quality, and operational auditability.

Where possible, the reviewer should not be the primary implementation author or the person who generated the CI evidence.

## 3. Review scope and evidence

The reviewer MUST inspect and record findings for each item:

| ID | Review area | Acceptance evidence |
|---|---|---|
| IA-01 | App identity and JWT | Verify App identity binding, RS256 signing, issuer, issued-at, expiry, and clock-skew handling. |
| IA-02 | Installation token exchange | Verify the exchange is independently governed, installation-scoped, and least-privilege. |
| IA-03 | API execution boundary | Verify every outbound GitHub API request passes IPL and Gateway; no direct network bypass. |
| IA-04 | Fail-closed behavior | Verify missing/unknown policy, DENY, malformed scope, and gateway errors do not execute network I/O. |
| IA-05 | Response validation | Verify status, content type, JSON contract, expiry, error responses, and malformed responses. |
| IA-06 | Credential protection | Verify private keys, JWTs, installation tokens, and authorization headers are absent from logs, artifacts, and audit records. |
| IA-07 | Audit integrity | Verify actor, operation, scope, decision, trace, outcome, and response digest are recorded without credentials. |
| IA-08 | Test adequacy | Inspect positive, negative, boundary, expiry, cache-scope, and regression coverage. |
| IA-09 | Dependency and workflow security | Inspect pinned dependencies, full-SHA-pinned Actions, workflow permissions, artifact handling, and supply-chain risks. |
| IA-10 | Limitations and residual risks | Confirm reference-runtime limitations are explicit and not represented as production enforcement. |

## 4. Required decision record

The reviewer must create a GitHub PR review on PR #12 and record:
- Reviewer GitHub login and review role.
- Exact reviewed commit SHA.
- Review URL / review identifier.
- Review timestamp.
- Decision: `ACCEPT`, `REQUEST_CHANGES`, or `COMMENT`.
- Findings, residual risks, and any conditions.
- Evidence manifest update by an authorized maintainer, preserving the original review URL and commit SHA.

Only an explicit GitHub review decision of `APPROVE` plus a matching manifest record may satisfy the independent acceptance gate. A comment or requested-changes review is not acceptance.

## 5. Acceptance rules

- Reviewer login MUST differ from `implementation_author_login`.
- Reviewed SHA MUST equal the candidate feature commit being evaluated.
- The PR must remain open and unmerged while acceptance evidence is collected.
- Any code change after review invalidates acceptance for the new head SHA and requires re-review.
- All IA-01 through IA-10 findings must be resolved or explicitly accepted as documented residual risks by the independent reviewer.
- Missing, stale, mismatched, or unverifiable evidence means `NOT_RECORDED`.

## 6. Current state

**Independent Acceptance: NOT RECORDED.**

No reviewer identity, review URL, approved review, or reviewed commit evidence is currently asserted by this document. The implementation author must request an appropriately qualified reviewer through GitHub. This protocol does not fabricate or self-approve that review.
