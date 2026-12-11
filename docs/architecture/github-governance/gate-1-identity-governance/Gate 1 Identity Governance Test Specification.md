# Gate 1 — Identity Governance Test Specification

- **Document ID:** G1-TEST-SPEC
- **Version:** 1.0.0
- **Status:** Draft — specification baseline for review; not runtime verification evidence
- **Date:** 2026-12-11
- **Repository scope:** GitHub identity, credential policy, repository authorization, token lifecycle, and governed approval
- **Architecture baseline:** `ADR-001-gate-1-architecture.md`, `COMPONENT-SPECIFICATION.md`, and `DECISION-CONTRACT.md`
- **Traceability:** `TEST-TRACEABILITY-MATRIX.md`

> **Source restoration note:** The Library source supplied for this task contained a literal `<!-- ... existing code ... -->` placeholder followed by two token-lifecycle requirements and nine test cases. The missing prose could not be recovered from that source. This version therefore preserves all nine visible test scenarios and completes the specification using the Gate 1 architecture decisions and requirements established in the associated repository work. Reconstructed requirements are identified as normative specification content; they are not represented as verbatim recovered source text.

## 1. Purpose

Define the functional, security, negative, boundary, audit, and evidence requirements for Gate 1 — GitHub Identity Governance. The specification is the test contract for subsequent implementation and CI work.

Gate 1 is a domain-specific enforcement boundary. It validates the authenticated actor, credential policy, target repository, token lifecycle, and approval evidence for a proposed GitHub operation. It does not replace the system-wide Intelligent Processing Layer (IPL), Stateful Orchestrator, or Tool Governance Gateway.

## 2. Scope and non-goals

### 2.1 In scope

- Resolve GitHub App installation identities and user identities from trusted verification evidence.
- Reject invalid, revoked, expired, unknown, or unverifiable credentials.
- Enforce credential-type and PAT permission/scope policy.
- Bind authorization to the exact GitHub owner and repository targeted by the operation.
- Require verifiable token-expiry evidence and issue near-expiry warnings.
- Enforce operation-specific approval requirements before execution.
- Produce non-secret, traceable audit evidence.
- Prevent credential resolution or GitHub execution unless the system-wide IPL/Gateway decision is explicitly `ALLOW`.

### 2.2 Out of scope

- Creating, storing, rotating, or revoking production credentials.
- Performing live GitHub Enterprise provisioning or organization administration.
- Implementing the runtime verifier, IPL, Orchestrator, Gateway, or GitHub execution adapter in this document-only change.
- Treating a passing specification review as proof that runtime controls or live GitHub permissions work.
- Approving every routine operation through HITL. Approval is an exception/control requirement driven by operation risk and policy.

## 3. Normative security invariants

1. **Verified identity only:** The effective principal MUST be derived from a trusted, verified authentication context. A caller-supplied header, request field, Git remote, Git configuration, credential metadata, or token prefix MUST NOT independently establish identity.
2. **Header spoofing resistance:** `X-IPL-Credential-Principal` is untrusted caller input unless it is injected and cryptographically bound by a trusted authentication boundary. Gate 1 MUST ignore/reject caller-provided values and MUST use the verified principal assertion from the trusted context.
3. **Fail closed:** Missing, unknown, malformed, stale, expired, contradictory, or unverifiable evidence MUST result in `DENY` or policy-defined `ESCALATE`; unknown MUST NOT be interpreted as permission.
4. **Independent authorization dimensions:** Identity validity, credential type, permission/scope, target repository, lifecycle, and approval are separate checks. Passing one check MUST NOT imply another.
5. **Exact resource binding:** Authorization MUST bind to the canonical owner and repository identity and to the registered operation. Similar names, caller labels, or repository installation presence alone are insufficient.
6. **IPL/Gateway ordering:** The system-wide IPL decision and Tool Governance Gateway policy MUST authorize the proposed operation before secret resolution or external tool execution.
7. **No execution on non-ALLOW:** For `DENY`, `ESCALATE`, missing decision, malformed decision, or unresolved `MODIFY`, the secret resolver and GitHub executor MUST NOT be called.
8. **MODIFY re-evaluation:** A `MODIFY` decision MUST produce a narrowed, canonical request and pass the complete validation and IPL decision sequence again. The original request MUST NOT be executed.
9. **Response validation:** GitHub responses MUST be checked against the intended operation and target resource before success is reported or state advances.
10. **Secret minimization:** Tokens, installation private keys, authorization headers, and secret values MUST NOT appear in logs, traces, audit records, test output, serialized contracts, or CI artifacts.
11. **Audit integrity:** Audit events MUST link the credential type, non-secret token identifier/fingerprint, resolved actor identity, target resource, decision, reason code, and trace context without storing secret material.
12. **HITL boundary:** Approval is required only where policy classifies the operation as approval-gated. Approval evidence MUST be bound to the exact actor, action, target, and request digest.

## 4. Architecture and enforcement sequence

```text
Application / Agent
        |
        v
Trusted Authentication Context
        |
        v
IPL Decision Engine
        |
        v
Stateful Orchestrator
        |
        v
Tool Governance Gateway
        |
        v
Gate 1 Identity Governance
  | Identity Validation
  | PAT Access Restriction
  | PAT Lifecycle Governance
  | Approval Governance
        |
        v
Credential Resolver (only after ALLOW)
        |
        v
Registered GitHub Operation Adapter
        |
        v
GitHub API
        |
        v
Response Validator
        |
        v
State Update + Non-secret Audit Evidence
```

### 4.1 Required evaluation order

1. Validate request schema, operation identifier, tenant/workload context, and trace context.
2. Obtain and validate trusted authentication evidence: issuer, subject, audience, signature/trust chain, freshness, and relevant claims.
3. Derive the principal exclusively from verified evidence.
4. Resolve the intended GitHub operation and canonical owner/repository target from the request contract.
5. Evaluate credential type, permission/scope, and resource binding.
6. Evaluate token lifecycle and expiry evidence.
7. Determine whether the operation is approval-gated; validate approval evidence if required.
8. Obtain the system-wide IPL decision and enforce Gateway policy.
9. Resolve secret material only after explicit `ALLOW`.
10. Execute through the registered GitHub adapter.
11. Validate response status, response schema, and returned resource identity.
12. Persist the decision, result, and audit evidence; advance state only after successful validation.

The exact placement of IPL and Gateway calls MUST follow the approved deployment contract. The sequence above expresses the invariant that no credential resolution or external operation occurs before all applicable authorization gates have passed.

## 5. Test module definitions

The four independently testable modules are:

| Module ID | Module | Responsibility |
|---|---|---|
| `G1-M01` | Identity Validation | Verify trusted authentication context; resolve GitHub App/User actor; reject invalid or unverifiable identity. |
| `G1-M02` | PAT Access Restriction | Enforce credential-type policy, least-privilege permissions, and exact owner/repository authorization. Repository authorization cases from the source matrix are grouped here as resource-scope controls. |
| `G1-M03` | PAT Lifecycle Governance | Require expiry evidence, reject non-expiring or malformed expiry data, and issue near-expiry alerts/audit events. |
| `G1-M04` | Approval Governance | Enforce risk-based approval requirements, evidence binding, approver authority, freshness, and replay protection for approval-gated operations. |

### 5.1 Source test-case identifier migration

The nine source test-case IDs `TC-G1-01` through `TC-G1-09` are retained. Their source module labels are normalized to the four-module structure above:

- Source `G1-M01` remains `G1-M01`.
- Source `G1-M02` remains `G1-M02`.
- Source `G1-M03` repository-scope cases are incorporated into `G1-M02` PAT Access Restriction.
- Source `G1-M04` lifecycle cases are normalized to `G1-M03` PAT Lifecycle Governance.
- `G1-M04` is assigned to the newly explicit Approval Governance module. This does not claim that approval cases existed in the incomplete source matrix.

## 6. Module requirements

### 6.1 G1-M01 — Identity Validation

- **G1-M01-REQ-01:** Accept only registered GitHub credential types and supported verification flows.
- **G1-M01-REQ-02:** For a valid GitHub App installation token, resolve the actor as `actor_type=Bot` and the canonical `<app>[bot]` login using the installation identity endpoint/verified installation evidence. Do not call the user `/user` endpoint for this App identity flow.
- **G1-M01-REQ-03:** For a valid fine-grained PAT, resolve the actor as `actor_type=User` and use the verified canonical username.
- **G1-M01-REQ-04:** Reject invalid, revoked, expired, malformed, or unverifiable tokens. A GitHub `401 Bad credentials` response MUST NOT be converted into an anonymous or guessed identity.
- **G1-M01-REQ-05:** Reject absent, untrusted, malformed, stale, or contradictory authentication context.
- **G1-M01-REQ-06:** Never derive a principal from `X-IPL-Credential-Principal` or another caller-controlled identity field.
- **G1-M01-REQ-07:** Bind the resolved actor to issuer, subject, audience, authentication method, evidence timestamp, and trace context.
- **G1-M01-REQ-08:** Keep raw tokens and authorization headers out of diagnostic and audit output.

### 6.2 G1-M02 — PAT Access Restriction

- **G1-M02-REQ-01:** Enforce the configured credential-type allowlist. When `allow_classic_pat=false`, classic PAT credentials (including `ghp_` tokens) MUST be blocked.
- **G1-M02-REQ-02:** Reject credentials with prohibited or excessive permissions, including policy-denied examples such as `delete_repo` or `admin:org`.
- **G1-M02-REQ-03:** Determine effective permissions from authoritative GitHub verification evidence or trusted installation/permission metadata; do not trust caller-declared scope.
- **G1-M02-REQ-04:** Bind the verified principal and credential permission evidence to the exact target owner/repository.
- **G1-M02-REQ-05:** Deny a credential scoped to `repo-A` when the requested operation targets `repo-B`.
- **G1-M02-REQ-06:** Permit a repository-scoped operation only when the verified installation/credential evidence and canonical target repository match and the requested operation is within granted permissions.
- **G1-M02-REQ-07:** Unknown permission, unknown credential type, missing repository evidence, or ambiguous repository identity MUST be denied.
- **G1-M02-REQ-08:** Repository access authorization MUST NOT be inferred solely from organization membership, Enterprise membership, or App installation on a different repository.

### 6.3 G1-M03 — PAT Lifecycle Governance

- **G1-M03-REQ-01:** Require authoritative token-expiry evidence. Missing `GitHub-Authentication-Token-Expiration` MUST fail closed for credential types governed by expiry policy.
- **G1-M03-REQ-02:** Parse expiry as a valid timestamp with an explicit timezone/UTC normalization rule. Reject malformed, impossible, or ambiguous values.
- **G1-M03-REQ-03:** Reject already-expired credentials before secret resolution and external execution.
- **G1-M03-REQ-04:** Emit a warning when the remaining lifetime is strictly less than seven days, unless a separately approved policy changes the threshold.
- **G1-M03-REQ-05:** At exactly seven days remaining, do not classify as “less than seven days”; test this boundary explicitly.
- **G1-M03-REQ-06:** Record a non-secret audit event containing credential type, token ID or keyed fingerprint, resolved actor identity, expiry timestamp, remaining lifetime, warning state, decision, and trace ID.
- **G1-M03-REQ-07:** Never persist the raw token, token prefix beyond the minimum classification needed, private key, or authorization header in the lifecycle audit event.
- **G1-M03-REQ-08:** Alert and audit failures MUST be observable; if mandatory audit persistence fails, the operation MUST fail closed according to the system audit policy.

### 6.4 G1-M04 — Approval Governance

- **G1-M04-REQ-01:** Maintain a policy-defined list of approval-gated GitHub operations. The list MUST be explicit and versioned; unknown operations MUST NOT silently bypass approval.
- **G1-M04-REQ-02:** Require approval only for operations classified as approval-gated by policy. Routine read-only operations MUST NOT be forced through HITL solely because Gate 1 is active.
- **G1-M04-REQ-03:** Validate approver identity from trusted authentication evidence and verify the approver's authority for the relevant repository/organization and operation.
- **G1-M04-REQ-04:** Bind approval evidence to the exact requester, approver, operation ID, canonical owner/repository, normalized request digest, policy version, decision, issuance time, and expiry.
- **G1-M04-REQ-05:** Deny execution when required approval is missing, rejected, expired, revoked, malformed, or issued by an unauthorized approver.
- **G1-M04-REQ-06:** Reject approval evidence bound to a different repository, operation, requester, or request digest.
- **G1-M04-REQ-07:** Prevent replay by enforcing unique approval identifiers and single-use or explicitly bounded reuse semantics.
- **G1-M04-REQ-08:** A material request modification after approval MUST invalidate the previous approval and require re-approval.
- **G1-M04-REQ-09:** An IPL `ESCALATE` decision MUST stop automatic execution and create a governed human-review state. It MUST NOT be treated as approval.
- **G1-M04-REQ-10:** Persist approval decision metadata and evidence references without storing secrets.

## 7. Test environment and fixtures

Tests MUST use isolated fixtures and deterministic fakes/mocks. No real PAT, App private key, production credential, or live destructive GitHub operation is required for the specification-level suite.

Required fixture categories:

- Valid GitHub App installation identity and valid fine-grained PAT identity.
- Invalid, revoked, expired, and malformed credential responses.
- Classic PAT policy disabled and prohibited permission sets.
- Repository A / Repository B fixtures with distinct canonical IDs.
- Missing, malformed, expired, exactly-seven-day, and less-than-seven-day expiry values.
- Trusted and untrusted authentication-context fixtures, including forged `X-IPL-Credential-Principal`.
- Approval records for valid, missing, denied, expired, stale, wrong-actor, wrong-resource, wrong-operation, changed-request, and replay scenarios.
- Instrumented resolver and executor spies to prove that non-ALLOW paths perform no secret resolution or external execution.
- Audit sink fixtures that can verify redaction and simulate persistence failure.

Tests MUST assert observable decisions, stable reason codes, state transitions, and collaborator call counts. They MUST NOT assert only that an exception was raised when the security property also requires proving that no downstream action occurred.

## 8. Detailed source test-case matrix

The original nine visible scenarios are preserved below. Module IDs reflect the normalized four-module model in Section 5.

| Test Case ID | Module | Test Scenario | Input / Condition | Expected Result |
|---|---|---|---|---|
| **TC-G1-01** | `G1-M01` | Valid GitHub App Identity Resolution | `ghs_` token + valid App Installation | `actor_type=Bot`, `login=<app>[bot]`; do not call `/user` API. |
| **TC-G1-02** | `G1-M01` | Valid Fine-grained PAT Resolution | `github_pat_` token + valid User | `actor_type=User`, `login=<username>` from verified identity. |
| **TC-G1-03** | `G1-M01` | Invalid / Revoked Token | Expired or invalid token; GitHub returns `401 Bad credentials` | Deny with stable `G1-M01` reason; no resolver or executor call. |
| **TC-G1-04** | `G1-M02` | Classic PAT Policy Violation | `ghp_` token; `allow_classic_pat=false` | Deny with `G1-M02` reason before secret resolution. |
| **TC-G1-05** | `G1-M02` | Over-privileged Scope Detection | Token permission includes prohibited `delete_repo` or `admin:org` | Deny with `G1-M02` reason; audit only non-secret evidence. |
| **TC-G1-06** | `G1-M02` | Unauthorized Repository Access | `github_pat_` scoped to `repo-A`, targeting `repo-B` | Deny with `G1-M02` resource-scope reason. |
| **TC-G1-07** | `G1-M02` | Authorized Repository Access | `ghs_` installation has verified access to `repo-A`, targeting `repo-A` | Pass the Gate 1 repository-scope check only; continue remaining gates. |
| **TC-G1-08** | `G1-M03` | Non-expiring / Missing Expiry Evidence | Missing `GitHub-Authentication-Token-Expiration` | Deny with `G1-M03` reason. |
| **TC-G1-09** | `G1-M03` | Near-Expiry Warning & Audit | Token expires in 3 days; warning threshold is less than 7 days | Continue only if all other gates allow; emit warning and create non-secret audit event. |

## 9. Additional negative, boundary, and approval test matrix

These cases are reconstructed requirements added to make the four-module specification testable. They are not represented as cases present in the incomplete source matrix.

| Test Case ID | Module | Scenario | Expected Result |
|---|---|---|---|
| **TC-G1-10** | `G1-M01` | Caller forges `X-IPL-Credential-Principal` while trusted context is absent | Deny; ignore caller principal; resolver/executor not called. |
| **TC-G1-11** | `G1-M01` | Trusted context has wrong issuer, audience, subject binding, signature, or stale timestamp | Deny with identity-evidence reason. |
| **TC-G1-12** | `G1-M01` | Caller principal header conflicts with verified principal | Verified principal remains authoritative; reject or record spoof attempt; never use caller value. |
| **TC-G1-13** | `G1-M02` | Credential type or permission is unknown | Deny; unknown is not permission. |
| **TC-G1-14** | `G1-M02` | Credential permission evidence does not match requested operation | Deny before secret resolution. |
| **TC-G1-15** | `G1-M02` | Target repository canonical ID differs from the verified repository | Deny; no state advance. |
| **TC-G1-16** | `G1-M03` | Expiry value is malformed, timezone-ambiguous, or already expired | Deny; no external execution. |
| **TC-G1-17** | `G1-M03` | Expiry is exactly seven days away | No “less than seven days” warning; record boundary outcome. |
| **TC-G1-18** | `G1-M03` | Mandatory audit persistence fails | Fail closed; no protected operation proceeds. |
| **TC-G1-19** | `G1-M04` | Approval-gated operation has no approval evidence | Deny or remain in pending-approval state; executor not called. |
| **TC-G1-20** | `G1-M04` | Approval is rejected, expired, revoked, or malformed | Deny; executor not called. |
| **TC-G1-21** | `G1-M04` | Approver identity is valid but approver lacks required authority | Deny. |
| **TC-G1-22** | `G1-M04` | Approval is bound to another repository, operation, requester, or request digest | Deny. |
| **TC-G1-23** | `G1-M04` | Previously consumed approval identifier is replayed | Deny and emit replay audit event. |
| **TC-G1-24** | `G1-M04` | Request changes after approval | Invalidate prior approval; require new approval. |
| **TC-G1-25** | `G1-M04` | Non-approval-gated read-only operation | Do not require HITL approval; all other gates still apply. |
| **TC-G1-26** | Cross-module | IPL returns `DENY` or `ESCALATE` | No secret resolution and no GitHub execution. |
| **TC-G1-27** | Cross-module | IPL returns `MODIFY` | Rebuild narrowed request and re-run every applicable check; do not execute original request. |
| **TC-G1-28** | Cross-module | GitHub response identifies a different owner/repository than requested | Reject response; do not report success or advance state. |
| **TC-G1-29** | Cross-module | Audit payload contains token/private-key/authorization-header material | Reject serialization; redact and fail evidence validation. |
| **TC-G1-30** | Cross-module | GitHub executor is invoked without an explicit, correlated IPL/Gateway ALLOW | Deny at the enforcement boundary; test must prove executor call count is zero. |

## 10. Decision and reason-code contract

The implementation MUST expose stable, machine-readable reason codes. Exact enum spellings are to be finalized in the implementation contract, but the following categories are mandatory:

| Category | Required reason-code meaning | Default outcome |
|---|---|---|
| Identity | Missing/invalid/untrusted authentication context | `DENY` |
| Identity | Invalid, revoked, expired, or unresolved GitHub credential | `DENY` |
| Credential policy | Disallowed credential type | `DENY` |
| Permission | Prohibited or excessive permission | `DENY` |
| Resource scope | Owner/repository mismatch or insufficient scope | `DENY` |
| Lifecycle | Missing/malformed/expired expiry evidence | `DENY` |
| Approval | Required approval missing/invalid/unauthorized/replayed | `DENY` or pending approval state |
| Approval | Human decision required | `ESCALATE` |
| Governance | Explicit IPL/Gateway denial | `DENY` |
| Governance | Request must be narrowed | `MODIFY` followed by full re-evaluation |
| Evidence | Mandatory audit or response validation failure | `DENY` |

An `ESCALATE` outcome is not an `ALLOW`, is not an approval, and MUST NOT trigger credential resolution or GitHub execution.

## 11. Audit and evidence requirements

Each decision/audit event MUST include, where applicable:

- Event ID and schema version.
- Tenant/workload identity and trusted resolved actor identity.
- Credential type and non-secret token ID or keyed fingerprint.
- Canonical owner/repository ID and registered operation ID.
- Policy version and approval policy reference.
- IPL/Gateway decision and stable reason code.
- Approval evidence reference and approver identity, when applicable.
- Expiry timestamp and near-expiry warning state, when applicable.
- Request digest and response-validation result.
- W3C trace context / correlation ID and event timestamp.

The event MUST NOT contain raw token material, private keys, authorization headers, secret-store payloads, or unredacted request fields that could expose credentials. Evidence MUST be bound to the exact tested commit and CI workflow run when used as verification evidence.

## 12. Test execution and CI requirements

- Unit tests MUST isolate each module and cover positive, negative, and boundary behavior.
- Contract tests MUST validate GitHub verification responses, expiry headers, IPL decisions, approval evidence, and response identity.
- Integration tests MUST instrument the secret resolver and GitHub executor to prove pre-authorization non-invocation.
- Approval tests MUST include both approval-required and approval-not-required paths.
- JUnit XML MUST be generated from actual test execution; placeholder or hand-authored PASS evidence is prohibited.
- CI evidence MUST identify commit SHA, workflow run, test command, test count, failures, errors, and artifact hashes.
- Focused Gate 1 tests and full regression MUST be separate, visible checks.
- A documentation-only commit MUST NOT claim runtime tests or live GitHub validation.
- Any test skipped because a trusted runtime verifier or integration is not yet implemented MUST be reported as NOT IMPLEMENTED / NOT RUN, not PASS.

## 13. Acceptance criteria and release gates

Gate 1 specification is complete for review only when:

- [ ] All nine visible source test cases are retained and mapped to stable module IDs.
- [ ] The four independent modules are specified: Identity Validation, PAT Access Restriction, PAT Lifecycle Governance, Approval Governance.
- [ ] The repository-scope cases are explicitly covered under PAT Access Restriction.
- [ ] The `X-IPL-Credential-Principal` trust boundary is explicit and tested.
- [ ] Approval evidence binding, approver authority, expiry, request-change invalidation, and replay protection are specified.
- [ ] Every requirement maps to positive/negative tests and expected outcomes.
- [ ] Reason-code and audit contracts are finalized before runtime implementation.
- [ ] Trusted authentication-context evidence sources are selected and documented.
- [ ] CI produces real, commit-bound JUnit and verification evidence.
- [ ] Focused and full-regression checks pass, with pre-existing failures separately documented.
- [ ] Independent review confirms no secret resolution or external execution can bypass IPL/Gateway authorization.

**Implementation acceptance is a separate gate.** This specification commit alone does not authorize runtime implementation, PR merge, credential creation, live GitHub writes, deployment, or production activation. PR #8 remains Draft and stacked on PR #7 until its dependency and review conditions are satisfied.

## 14. Open decisions

1. Confirm the authoritative runtime authentication-context verifier and its trust configuration.
2. Confirm the GitHub API evidence sources used to determine fine-grained PAT permissions and App installation repository permissions.
3. Finalize the policy allowlist/denylist for PAT permission sets and approval-gated operations.
4. Finalize approval authority mapping, approval lifetime, and single-use semantics.
5. Finalize stable reason-code identifiers and audit schema version.
6. Define the exact behavior when GitHub does not provide expiry metadata for a credential class; default is fail closed where expiry is mandatory.

---

**Document control:** This is a reconstructed and completed specification baseline based on the visible source matrix, the supplied lifecycle/audit requirements, and the Gate 1 architecture work in this repository. It must be reviewed before implementation.