# Gate 1 — Identity Governance Test Specification

- **Document ID:** G1-TEST-SPEC
- **Version:** 1.1.0
- **Status:** Draft — specification baseline for review; not runtime verification evidence
- **Date:** 2026-12-11
- **Repository scope:** GitHub identity, credential policy, repository authorization, token lifecycle, and governed approval
- **Architecture baseline:** `ADR-001-gate-1-architecture.md`, `COMPONENT-SPECIFICATION.md`, and `DECISION-CONTRACT.md`
- **Traceability:** `TEST-TRACEABILITY-MATRIX.md`
- **Canonical module source:** `CANONICAL-MODULE-MAP.md`

> **Source restoration note:** The Library source supplied for this task contained an HTML comment placeholder followed by two token-lifecycle requirements and nine test cases. The missing prose could not be recovered from that source. This version therefore preserves all nine visible test scenarios and completes the specification using the Gate 1 architecture decisions and requirements established in the associated repository work. Reconstructed requirements are identified as normative specification content; they are not represented as verbatim recovered source text.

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

## 5. Canonical test module and shared-control definitions

The four primary modules are fixed by CANONICAL-MODULE-MAP.md:

| Module ID | Canonical module | Responsibility |
|---|---|---|
| G1-M01 | Identity Validation | Verified authentication context and GitHub actor identity. |
| G1-M02 | PAT Access Restriction | GitHub Enterprise PAT access policy and IPL PAT-specific policy. |
| G1-M03 | PAT Lifecycle Governance | PAT expiry, IPL maximum age, warning and lifecycle audit. |
| G1-M04 | Approval Governance | GitHub Fine-grained PAT approval and IPL operation approval, independently. |

G1-C01 — Credential & Resource Scope Binding is a shared cross-cutting control, not a fifth primary module and not part of PAT-specific G1-M02. It applies to PAT and GitHub App credential types, validating exact principal, credential, resource, repository ID/full name, operation and permission binding.

### 5.1 Source test-case identifier migration

The nine source-visible IDs TC-G1-01 through TC-G1-09 remain unchanged. Canonical assignment:
- TC-G1-01..03 → G1-M01.
- TC-G1-04..05 → G1-M02.
- TC-G1-06..07 → G1-C01 (repository-scope cases are cross-cutting).
- TC-G1-08..09 → G1-M03.
- TC-G1-19..25 → G1-M04 (reconstructed approval tests).

### 5.2 Policy ownership and separation

| Module/control | GitHub Enterprise external policy/evidence | IPL internal policy/evidence |
|---|---|---|
| G1-M02 | Fine-grained PAT and Classic PAT Enterprise access restriction and actual API access result | PAT type allowlist, PAT permission ceilings and operation-specific policy |
| G1-C01 | Verified repository permissions and GitHub App installation repository selection | Canonical target binding and least-privilege operation/resource policy |
| G1-M03 | Authoritative PAT expiry evidence and Enterprise maximum-lifetime configuration | IPL maximum age, warning threshold and audit policy |
| G1-M04 | Fine-grained PAT approval state; Classic PAT approval is NOT_APPLICABLE | Risk-based operation approval, trusted human authority, request binding and replay prevention |

GitHub App installation-token expiry is obtained from the App token adapter's expires_at evidence, not the PAT expiration header. GitHub Enterprise policy success never substitutes for IPL ALLOW; IPL policy success never proves GitHub Enterprise policy configuration.

## 6. Module requirements

### 6.1 G1-M01 — Identity Validation

- **G1-M01-REQ-01:** Accept only registered credential types and supported verification flows.
- **G1-M01-REQ-02:** Resolve GitHub App installation credentials to a verified BOT/App identity using an App-specific verification flow.
- **G1-M01-REQ-03:** Resolve PAT identity to the verified canonical USER identity.
- **G1-M01-REQ-04:** Reject invalid, revoked, expired, malformed or unverifiable GitHub credentials.
- **G1-M01-REQ-05:** Reject absent, untrusted, stale or contradictory authentication context.
- **G1-M01-REQ-06:** Never derive the principal from X-IPL-Credential-Principal or other caller-controlled identity fields.
- **G1-M01-REQ-07:** Bind principal to issuer, subject, audience, tenant/workload scope, authentication time, verifier and trace context.
- **G1-M01-REQ-08:** Keep tokens and authorization headers out of diagnostics and audit output.

### 6.2 G1-M02 — PAT Access Restriction

- **G1-M02-REQ-01:** Evaluate GitHub Enterprise fine-grained PAT and Classic PAT access policies from authoritative external evidence.
- **G1-M02-REQ-02:** Verify actual GitHub API access outcome where permitted; do not infer Enterprise policy from IPL configuration.
- **G1-M02-REQ-03:** Enforce IPL's PAT subtype allowlist independently; when Classic PAT is disabled internally, reject Classic PAT before resolution.
- **G1-M02-REQ-04:** Reject prohibited/excessive PAT permissions such as delete_repo or admin:org under the approved policy.
- **G1-M02-REQ-05:** Determine effective PAT permissions from authoritative evidence; never trust caller-declared scope.
- **G1-M02-REQ-06:** Record GitHub Enterprise and IPL decisions separately with policy owner, version and reason code.

### 6.3 G1-C01 — Credential & Resource Scope Binding (cross-cutting)

- **G1-C01-REQ-01:** Apply resource binding to every registered credential type; do not model GitHub App installation tokens as PATs.
- **G1-C01-REQ-02:** Bind principal, credential evidence, exact owner, immutable repository ID, repository full name and registered operation.
- **G1-C01-REQ-03:** Deny when repository ID and owner/repository full name disagree.
- **G1-C01-REQ-04:** Deny PAT repo-A evidence when the requested target is repo-B.
- **G1-C01-REQ-05:** Permit App installation operations only for repositories in the verified installation selection.
- **G1-C01-REQ-06:** Verify the requested operation is included in the credential's authoritative granted permission subset.
- **G1-C01-REQ-07:** Deny unknown credential types, unknown permissions and missing/ambiguous resource evidence.
- **G1-C01-REQ-08:** Never infer repository access from Enterprise/org membership or an unrelated App installation.

### 6.4 G1-M03 — PAT Lifecycle Governance

- **G1-M03-REQ-01:** Require authoritative PAT expiry evidence where expiry is mandatory.
- **G1-M03-REQ-02:** Parse expiry using a documented timezone normalization rule; reject malformed/ambiguous values.
- **G1-M03-REQ-03:** Reject already-expired PATs before credential resolution and external execution.
- **G1-M03-REQ-04:** Apply the IPL maximum PAT age independently from GitHub Enterprise lifetime configuration.
- **G1-M03-REQ-05:** Emit a warning when remaining PAT lifetime is strictly less than seven days under the current exclusive-boundary policy.
- **G1-M03-REQ-06:** Exactly seven days remaining is not classified as less than seven days.
- **G1-M03-REQ-07:** Record non-secret credential ID/keyed fingerprint, actor, expiry, remaining lifetime, warning, policy version, reason code and trace ID.
- **G1-M03-REQ-08:** Fail closed if mandatory lifecycle audit persistence fails.
- GitHub App installation-token expires_at belongs to the App credential adapter's lifecycle check, not the PAT-only expiration-header contract.

### 6.5 G1-M04 — Approval Governance

- **G1-M04-REQ-01:** Maintain a versioned GitHub Fine-grained PAT approval policy and verify actual approval state.
- **G1-M04-REQ-02:** Mark GitHub Classic PAT approval as NOT_APPLICABLE; continue to enforce Classic PAT access restriction.
- **G1-M04-REQ-03:** Maintain a separate versioned IPL list of approval-gated operations.
- **G1-M04-REQ-04:** Require IPL approval only for operations explicitly classified as approval-gated; routine read-only operations do not automatically require HITL.
- **G1-M04-REQ-05:** Verify approver identity and authority from trusted authentication evidence.
- **G1-M04-REQ-06:** Bind approval to requester, approver, operation, canonical resource, request digest, policy version, issuance and expiry.
- **G1-M04-REQ-07:** Reject missing, pending, rejected, expired, revoked, malformed, wrong-scope or replayed approval.
- **G1-M04-REQ-08:** Material request change invalidates prior approval and requires re-approval.
- **G1-M04-REQ-09:** IPL ESCALATE creates human review; it is not approval and cannot execute.
- **G1-M04-REQ-10:** Persist non-secret approval references and decision metadata only.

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

The original nine source-visible scenarios are retained; TC-G1-06 and TC-G1-07 are assigned to shared G1-C01 because they are resource-binding controls.

| Test Case ID | Module/control | Test Scenario | Input / Condition | Expected Result |
|---|---|---|---|---|
| **TC-G1-01** | G1-M01 | Valid GitHub App Identity Resolution | Valid App installation credential | Resolve verified BOT/App identity; do not substitute user identity endpoint. |
| **TC-G1-02** | G1-M01 | Valid Fine-grained PAT Resolution | Valid user PAT | Resolve canonical USER identity from verified evidence. |
| **TC-G1-03** | G1-M01 | Invalid / Revoked Credential | GitHub invalid-credential response | DENY; no guessed identity, secret resolution or execution. |
| **TC-G1-04** | G1-M02 | Classic PAT Policy Violation | Classic PAT blocked by applicable Enterprise or IPL policy | DENY with external/internal policy decision recorded separately. |
| **TC-G1-05** | G1-M02 | Over-privileged PAT Permission | PAT has prohibited permission | DENY with PAT policy reason code. |
| **TC-G1-06** | G1-C01 | Unauthorized Repository Access | PAT scoped to repo-A; target repo-B | DENY with resource-scope reason. |
| **TC-G1-07** | G1-C01 | Authorized App Repository Access | App installation explicitly selects repo-A; target repo-A | Pass resource-scope check only; continue other gates. |
| **TC-G1-08** | G1-M03 | Missing PAT Expiry Evidence | Required PAT expiry evidence absent | DENY. |
| **TC-G1-09** | G1-M03 | Near-expiry PAT Warning & Audit | PAT expires in 3 days | Emit warning + non-secret audit; proceed only if all other checks pass. |

## 9. Additional negative, boundary, and approval test matrix

These cases are reconstructed requirements added to make the specification testable; they are not represented as verbatim source cases.

| Test Case ID | Module/control | Scenario | Expected Result |
|---|---|---|---|
| **TC-G1-10** | G1-M01 | Caller forges X-IPL-Credential-Principal while verified context is absent | DENY; resolver/executor not called. |
| **TC-G1-11** | G1-M01 | Trusted context has wrong issuer, audience, signature, subject binding or stale timestamp | DENY with identity reason. |
| **TC-G1-12** | G1-M01 | Caller principal conflicts with verified principal | Verified principal remains authoritative; ignore caller assertion and audit safely. |
| **TC-G1-13** | G1-C01 | Unknown credential type or permission evidence is unverifiable | DENY. |
| **TC-G1-14** | G1-C01 | Credential permission does not cover requested operation | DENY before resolution. |
| **TC-G1-15** | G1-C01 | Repository ID differs from verified owner/repository full name | DENY; no state advance. |
| **TC-G1-16** | G1-M03 | PAT expiry malformed, timezone-ambiguous or already expired | DENY. |
| **TC-G1-17** | G1-M03 | PAT expires exactly seven days from observation time | No less-than-seven-days warning under exclusive threshold. |
| **TC-G1-18** | G1-M03 | Mandatory lifecycle audit persistence fails | DENY protected operation. |
| **TC-G1-19** | G1-M04 | GitHub Fine-grained PAT approval required but missing/pending | DENY/pending; executor not called. |
| **TC-G1-20** | G1-M04 | GitHub PAT approval rejected, expired or unverifiable | DENY. |
| **TC-G1-21** | G1-M04 | IPL approval-gated operation has no approval evidence | ESCALATE/pending; executor not called. |
| **TC-G1-22** | G1-M04 | Approver identity valid but authority insufficient | DENY. |
| **TC-G1-23** | G1-M04 | Approval bound to another repository, operation, requester or request digest | DENY. |
| **TC-G1-24** | G1-M04 | Consumed approval identifier replayed | DENY + replay audit event. |
| **TC-G1-25** | G1-M04 | Material request change after approval | Invalidate prior approval; require re-approval. |
| **TC-G1-26** | Cross-module | IPL/Gateway returns DENY or ESCALATE | Resolver=0 and executor=0. |
| **TC-G1-27** | Cross-module | IPL returns MODIFY | Rebuild narrowed request and re-run all applicable checks; original request is never executed. |
| **TC-G1-28** | Cross-module | GitHub response identifies a different owner/repository | Reject response; no success report or state advance. |
| **TC-G1-29** | Cross-module | Audit/evidence contains token/private-key/authorization-header material | Reject serialization; evidence scan fails. |
| **TC-G1-30** | Cross-module | Executor invoked without correlated explicit IPL/Gateway ALLOW | DENY; executor call count=0. |

## 10. Decision and reason-code contract

All reason-code identifiers MUST match DECISION-CONTRACT.md and CANONICAL-MODULE-MAP.md. Decisions MUST record both module/control ID and policy_domain.

| Control | External GitHub reason example | IPL internal reason example | Expected handling |
|---|---|---|---|
| G1-M01 | G1_GITHUB_CREDENTIAL_INVALID | G1_IDENTITY_CONTEXT_MISSING | DENY |
| G1-M02 | G1_GHE_PAT_ACCESS_RESTRICTED | G1_IPL_PAT_TYPE_BLOCKED | DENY; keep outcomes distinct |
| G1-C01 | GitHub permission/installation evidence failure | G1_CREDENTIAL_PERMISSION_UNVERIFIED or G1_RESOURCE_SCOPE_MISMATCH | DENY |
| G1-M03 | G1_PAT_LIFECYCLE_EXPIRY_MISSING | G1_IPL_PAT_MAX_AGE_EXCEEDED | DENY; near-expiry is WARN |
| G1-M04 | G1_GHE_APPROVAL_PENDING | G1_IPL_APPROVAL_REQUIRED | DENY/pending or ESCALATE/pending |
| Cross-module | — | G1_GOVERNANCE_DECISION_NOT_ALLOW | No resolver/executor unless explicit ALLOW |

ESCALATE is neither ALLOW nor approval. MODIFY requires full validation and decision re-evaluation. GitHub Enterprise authorization and IPL authorization are independent, and all applicable checks must pass.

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

Specification consolidation is complete for independent review only when:

- [ ] CANONICAL-MODULE-MAP.md is the single authoritative module/control registry.
- [ ] G1-M01..G1-M04 have the canonical names Identity Validation, PAT Access Restriction, PAT Lifecycle Governance and Approval Governance.
- [ ] G1-C01 is a shared cross-cutting Credential & Resource Scope Binding control, not a fifth primary module and not nested under PAT-only G1-M02.
- [ ] TC-G1-06 and TC-G1-07 retain their IDs and map to G1-C01.
- [ ] GitHub Enterprise PAT policy and IPL PAT policy are separate, attributable decisions.
- [ ] GitHub Fine-grained PAT approval and IPL operation approval are separate controls; Classic PAT approval is NOT_APPLICABLE.
- [ ] PAT expiry evidence is not confused with GitHub App installation token expires_at handling.
- [ ] Every normative requirement maps to tests, expected decisions, reason codes and evidence.
- [ ] The Verified Authentication Context remains the only source of effective principal; caller identity headers never establish principal.
- [ ] CI evidence requirements are module-specific, real, non-secret and commit/workflow-bound.
- [ ] Focused Gate 1 runtime tests and full regression are run before runtime implementation acceptance; NOT_RUN/UNKNOWN is not PASS.
- [ ] Independent review confirms no credential resolution or external execution before explicit IPL/Gateway ALLOW.

**Implementation acceptance, merge authorization and production activation are separate gates.** This specification-only change does not authorize runtime implementation, merge to main, credential creation, live GitHub writes, deployment or production activation.

## 14. Open decisions

1. Confirm the authoritative runtime authentication-context verifier and its trust configuration.
2. Confirm the GitHub API evidence sources used to determine fine-grained PAT permissions and App installation repository permissions.
3. Finalize the policy allowlist/denylist for PAT permission sets and approval-gated operations.
4. Finalize approval authority mapping, approval lifetime, and single-use semantics.
5. Finalize stable reason-code identifiers and audit schema version.
6. Define the exact behavior when GitHub does not provide expiry metadata for a credential class; default is fail closed where expiry is mandatory.

---

**Document control:** This is a reconstructed and completed specification baseline based on the visible source matrix, the supplied lifecycle/audit requirements, and the Gate 1 architecture work in this repository. It must be reviewed before implementation.
## 14. Enterprise PAT policy, approval, and lifecycle test cases — version 1.1.0

Fine-grained PAT and Classic PAT restriction settings are tested independently. `ALLOW_ORGS_CONFIGURE` follows Organization access settings; Enterprise `RESTRICT` and `ALLOW` cannot be overridden. The public-resource exception applies only to the applicable public access operation and does not replace operation permission or IPL authorization.

Fine-grained PAT approval tests distinguish Enterprise `ALLOW_ORGS_TO_CONFIGURE`, `REQUIRE_APPROVAL`, and `DISABLE_APPROVAL`; delegated Organization `REQUIRE_ADMIN_APPROVAL` / `DO_NOT_REQUIRE_APPROVAL`; public read exception; and Organization-owner auto-approval. Classic PAT approval is NOT_APPLICABLE.

Fine-grained PAT lifetime defaults to 366 days unless a stricter configured maximum applies. Classic PAT has no default expiration requirement unless an Enterprise/Organization maximum is configured. IPL max age remains independent. App installation-token expires_at is validated by its own adapter.

### 14.1 Test IDs TC-G1-31 through TC-G1-62

| Test ID | Module/control | policy_domain | reason_code | expected_outcome | evidence_reference |
|---|---|---|---|---|---|
| TC-G1-31 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ACCESS_RESTRICTED | DENY | FG PAT; Enterprise RESTRICT; private target |
| TC-G1-32 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED | ALLOW | FG PAT; Enterprise ALLOW; private target |
| TC-G1-33 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ORG_POLICY_RESTRICTED | DENY | FG PAT; delegated mode; Organization RESTRICT |
| TC-G1-34 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ORG_POLICY_ALLOWED | ALLOW | FG PAT; delegated mode; Organization ALLOW |
| TC-G1-35 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION | ALLOW | FG PAT public read; permission check still applies |
| TC-G1-36 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT | DENY | FG PAT policy timeout; fail-closed |
| TC-G1-37 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ACCESS_RESTRICTED | DENY | Classic PAT; Enterprise RESTRICT; private target |
| TC-G1-38 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED | ALLOW | Classic PAT; Enterprise ALLOW; private target |
| TC-G1-39 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ORG_POLICY_RESTRICTED | DENY | Classic PAT; delegated mode; Organization RESTRICT |
| TC-G1-40 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_ORG_POLICY_ALLOWED | ALLOW | Classic PAT; delegated mode; Organization ALLOW |
| TC-G1-41 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION | ALLOW | Classic PAT public read; permission check still applies |
| TC-G1-42 | G1-M02 | GITHUB_ENTERPRISE | G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT | DENY | Classic PAT policy timeout; fail-closed |
| TC-G1-43 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_PENDING | DENY | FG PAT; Enterprise requires approval; pending |
| TC-G1-44 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_APPROVED | ALLOW | FG PAT; Enterprise requires approval; approved |
| TC-G1-45 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_DISABLED_BY_ENTERPRISE | ALLOW | FG PAT; Enterprise disables approval |
| TC-G1-46 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_PENDING | DENY | Delegated mode; Organization requires approval; pending |
| TC-G1-47 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_NOT_REQUIRED | ALLOW | Delegated mode; Organization does not require approval |
| TC-G1-48 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_PUBLIC_RESOURCE_EXCEPTION | ALLOW | FG PAT public read; approval exception |
| TC-G1-49 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_NOT_APPLICABLE_CLASSIC | NOT_APPLICABLE | Classic PAT approval N/A; access restriction remains |
| TC-G1-50 | G1-M04 | GITHUB_ENTERPRISE | G1_GHE_APPROVAL_OWNER_AUTO_APPROVED | ALLOW | Organization-owner-created FG PAT |
| TC-G1-51 | G1-M03 | GITHUB_ENTERPRISE | G1_PAT_LIFECYCLE_EXPIRY_VALID | ALLOW | FG PAT within default 366-day maximum |
| TC-G1-52 | G1-M03 | GITHUB_ENTERPRISE | G1_PAT_LIFECYCLE_DEFAULT_MAX_AGE_EXCEEDED | DENY | FG PAT exceeds 366-day maximum |
| TC-G1-53 | G1-M03 | GITHUB_ENTERPRISE | G1_PAT_LIFECYCLE_NO_DEFAULT_EXPIRY | ALLOW | Classic PAT without expiry and no configured maximum |
| TC-G1-54 | G1-M03 | GITHUB_ENTERPRISE | G1_PAT_LIFECYCLE_ENTERPRISE_MAX_AGE_EXCEEDED | DENY | Classic PAT exceeds configured Enterprise maximum |
| TC-G1-55 | G1-M03 | IPL_INTERNAL | G1_IPL_PAT_MAX_AGE_EXCEEDED | DENY | IPL maximum credential age enforced separately |
| TC-G1-56 | G1-C01 | CROSS_CUTTING | G1_APP_TOKEN_EXPIRY_VALID | ALLOW | App token creation response expires_at |
| TC-G1-57 | G1-C01 | CROSS_CUTTING | G1_APP_TOKEN_EXPIRY_MISSING | DENY | App token expires_at missing; no PAT header substitution |
| TC-G1-58 | G1-C01 | CROSS_CUTTING | G1_APP_TOKEN_EXPIRED | DENY | App adapter reports expired installation token |
| TC-G1-59 | Cross-module | CROSS_CUTTING | G1_EVIDENCE_SCHEMA_INVALID | DENY | CredentialMetadata/CredentialEvidence schema negative cases |
| TC-G1-60 | Cross-module | CROSS_CUTTING | G1_EVIDENCE_SCHEMA_VALID | ALLOW | Credential and AuthorizationDecision schema valid |
| TC-G1-61 | G1-M04 | GITHUB_ENTERPRISE | G1_EVIDENCE_SCHEMA_VALID | ALLOW | GitHub PAT approval evidence schema |
| TC-G1-62 | G1-M04 | IPL_INTERNAL | G1_EVIDENCE_SCHEMA_VALID | ALLOW | IPL operation approval evidence schema |

These tests use fake policy/evidence values. They do not read live Enterprise settings or execute GitHub operations. Their required evidence paths and reason codes are normative in TEST-TRACEABILITY-MATRIX.md.
