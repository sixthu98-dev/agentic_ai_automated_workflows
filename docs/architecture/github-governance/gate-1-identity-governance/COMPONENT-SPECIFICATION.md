# Gate 1 — Identity Governance Component Specification

> Canonical module/control registry: CANONICAL-MODULE-MAP.md.

- **Status:** Draft — WP0/WP1 baseline
- **Version:** 0.1.0
- **Parent:** IPL / Tool Governance Gateway
- **Scope:** Four primary Gate 1 modules and shared G1-C01 credential/resource-scope control
- **Implementation status:** Specification only; no runtime component is created by this document

## 1. Purpose

Gate 1 is the GitHub domain governance boundary that verifies the authenticated actor and credential/resource constraints for a proposed GitHub operation. It is called by the Tool Governance Gateway after request normalization and before GitHub execution.

Gate 1 is not:
- the system-wide IPL decision engine;
- the Stateful Orchestrator;
- a credential database or secret store;
- a GitHub API executor;
- proof of Enterprise provisioning or live GitHub access.

## 2. Logical placement

```text
Application / Agent
        |
        v
Canonical GitHub Operation Request
        |
        v
IPL — policy / risk decision authority
        |
        v
Stateful Orchestrator
        |
        v
Tool Governance Gateway
        |
        v
Gate 1 — GitHub Identity Governance
  + G1-M01 Identity Validation
  + G1-M02 PAT Access Restriction
  + G1-M03 PAT Lifecycle Governance
  + G1-M04 Approval Governance
  + G1-C01 Credential & Resource Scope Binding (cross-cutting)
        |
        v
Registered GitHub Execution Adapter
        |
        v
GitHub API
```

The diagram describes the target boundary. The inspected repository does not yet contain the complete Stateful Orchestrator/Gateway-to-GitHub execution path.

## 3. Component responsibilities

| Component | Responsibility | Required input | Output |
|---|---|---|---|
| Authentication Context Verifier | Verify issuer, subject, audience, freshness, tenant/workload binding and provenance | Authentication assertion and trusted verifier configuration | Verified principal evidence or failure |
| G1-M01 Identity Validation | Resolve User/Bot/Workload actor from trusted context and GitHub verification evidence | Verified principal and GitHub identity result | Resolved actor identity |
| G1-M02 PAT Access Restriction | Check GitHub Enterprise PAT access restriction and IPL PAT-specific credential/permission policy as separate decisions | PAT subtype, Enterprise policy evidence, verified PAT permission evidence, IPL policy version | External and internal policy results with separate reason codes |
| G1-M03 PAT Lifecycle Governance | Check PAT expiry evidence, IPL maximum age, warning boundaries and non-secret audit | PAT expiry evidence, observation time, lifecycle policy | Pass/deny/warning and audit event |
| G1-M04 Approval Governance | Check GitHub Fine-grained PAT approval and IPL operation-level approver authority independently | GitHub PAT approval evidence, operation risk classification, trusted approver evidence | External approval result and/or IPL approval result |
| G1-C01 Credential & Resource Scope Binding | Bind any supported credential type to principal, exact target resource, operation and verified permission; validate App installation repository selection | Credential evidence, credential-type adapter result, canonical repository ID/full name, operation contract | Shared pass/deny resource-scope decision |
| IPL Decision Interface | Apply system-wide goal, context, policy, risk, safety and execution decision | Canonical request plus Gate 1 evidence | ALLOW / DENY / MODIFY / ESCALATE |
| Tool Governance Gateway | Enforce ordered checks, credential-resolution boundary, execution, response validation and evidence correlation | Request and governance results | Execution result and validated evidence |

## 4. Module requirements

### G1-M01 — Identity Validation

- The effective principal MUST come from a trusted, verified authentication context; caller-supplied identity headers are untrusted.
- GitHub App installation identity and human PAT identity MUST remain distinguishable.
- Valid GitHub App installation credentials resolve to verified App bot identity using an App-specific verification flow.
- Valid user PAT identity resolves to the verified canonical user identity.
- Invalid, revoked, expired, stale, malformed, or unverifiable identity evidence is denied.
- A conflicting X-IPL-Credential-Principal value MUST NOT override the verified principal; record a sanitized security event where policy requires.

### G1-M02 — PAT Access Restriction

- This module is PAT-specific. GitHub App installation tokens are not PATs and MUST NOT be evaluated as PATs.
- Evaluate GitHub Enterprise Fine-grained PAT and Classic PAT access restriction using authoritative Enterprise policy evidence and actual API authorization outcomes.
- Evaluate IPL-owned PAT allowlist, prohibited permission sets, and operation-specific least-privilege constraints independently from GitHub policy.
- A GitHub Enterprise policy result MUST NOT be inferred from allow_classic_pat or another IPL config value.
- An IPL policy result MUST NOT be treated as proof that GitHub Enterprise permits access.
- Unknown PAT subtype, missing Enterprise policy evidence, or unknown PAT permission fails closed.

### G1-C01 — Credential & Resource Scope Binding (cross-cutting)

- Apply to all supported credential types, including fine-grained/classic PATs where allowed and GitHub App installation tokens.
- Bind verified principal, credential evidence, owner, immutable repository ID, repository full name, registered operation and permission grant.
- Deny when repository ID and owner/repository full name disagree.
- Deny PAT repo-A evidence used against repo-B.
- Permit an App installation operation only when the exact repository is in the verified installation repository selection and the requested operation is within granted permissions.
- Never infer repository access from Enterprise/org membership or an App installation on a different repository.
- Missing, ambiguous, stale, or contradictory resource evidence is denied.

### G1-M03 — PAT Lifecycle Governance

- Require authoritative PAT expiry evidence from the selected GitHub host/API contract; validate parsing, timezone normalization and observation time.
- Reject missing, malformed, or already-expired PAT expiry evidence where expiry is mandatory.
- Apply the IPL maximum PAT age and configured near-expiry warning threshold as separate internal policy checks.
- Preserve the less-than-seven-days warning rule as a configurable example policy; exactly seven days is not less than seven days under the current exclusive boundary.
- Record only non-secret credential ID/keyed fingerprint, resolved actor, expiry, remaining lifetime, warning, policy version and trace ID.
- Failure of mandatory lifecycle audit persistence fails closed.
- GitHub App installation-token expires_at is validated by the App credential adapter and is not a PAT expiry-header test.

### G1-M04 — Approval Governance

- Maintain separate evidence and decision records for GitHub Fine-grained PAT approval and IPL operation approval.
- GitHub PAT approval applies only to Fine-grained PATs under the configured Enterprise/Organization policy; Classic PAT approval is NOT_APPLICABLE.
- IPL approval is required only for explicitly versioned approval-gated operations; routine read-only operations do not automatically require HITL.
- Verify approver identity and authority from trusted authentication evidence.
- Bind IPL approval to requester, approver, operation, canonical resource, request digest, policy version, issue time and expiry.
- Reject missing, pending, rejected, expired, revoked, malformed, wrong-scope or replayed approval evidence.
- An ESCALATE decision creates a human-review state; it is not approval and cannot authorize execution.

## 5. Trust and data boundaries

Keep these records separate:

- **VerifiedPrincipalEvidence:** verifier identity, issuer, subject, audience, authentication time/freshness, scope, verification result.
- **CredentialMetadata:** non-secret lookup metadata such as credential ID/type, owner, repository, purpose.
- **CredentialEvidence:** verified identity, owner/repository, permissions, actor authorization, evidence provenance and time.
- **AuthorizationDecision:** decision ID, outcome, reason code, policy version, request digest.
- **ExecutionResult:** operation ID, status, response identity, returned resource/ref/SHA and postcondition result.
- **AuditEvidence:** non-secret references and integrity metadata.

Credential metadata is not identity evidence. A successful Secret Service lookup is not proof of GitHub identity or repository permission.

## 6. Existing reusable implementation

| Existing path | Reuse boundary |
|---|---|
| `integrations/github/endpoint_validator.py` | Exact registered REST/GraphQL endpoint contracts |
| `integrations/github/credential_provider.py` | Credential policy, verified evidence checks, secret resolution, in-memory installation-token cache |
| `integrations/secrets/linux_secret_service.py` | Durable secret bytes and non-secret credential metadata |
| `integrations/git/credential_helper.py` | Git credential protocol parsing and provider delegation |
| `ipl/governance.py` | Existing model-provider policy interface; preserve unchanged |
| `orchestration/model_router.py` | Existing model route orchestration interface; preserve unchanged |

Do not duplicate these responsibilities. The credential provider's `CredentialDecision` currently has ALLOW/DENY/ESCALATE outcomes; the system-wide IPL contract remains ALLOW/DENY/MODIFY/ESCALATE.

## 7. Failure behavior

| Condition | Required behavior |
|---|---|
| Missing, invalid, stale, or untrusted authentication context | DENY or ESCALATE; no principal inference |
| Unknown credential or endpoint contract | DENY |
| PAT violates credential policy | DENY |
| Missing/insufficient permission evidence | DENY |
| Owner/repository mismatch | DENY |
| Missing or unverifiable expiry | DENY |
| Near-expiry within configured threshold | Warning + audit; access may pass if all other gates pass |
| IPL decision is not ALLOW | No credential resolution and no external execution |
| Response is malformed or targets the wrong resource | Do not report success; do not advance state |

## 8. Non-functional requirements

- Fail closed on unknown or contradictory data.
- Least privilege and exact resource binding.
- No secret values in contracts, logs, traces, error messages, or test artifacts.
- Deterministic policy decisions with stable reason codes.
- Evidence must be attributable to a verifier and observation time.
- Unit tests must use fakes; live Enterprise/GitHub access is a separate controlled verification gate.

## 9. Known gaps

- No inspected implementation of the Gate 1 principal verifier or system-wide GitHub operation Gateway was found in the WP0 paths.
- Existing `GitHubCredentialProvider` checks evidence passed to it; it does not itself prove the origin/authenticity of that evidence.
- Existing tests inspected do not cover the supplied nine Gate 1 test cases as a complete suite.
- The uploaded source specification is truncated/partial; this component specification preserves the visible requirements and labels additional architecture controls as constraints, not source-derived test cases.
## 10. Enterprise PAT policy and approval correction

GitHub Enterprise Cloud has independent Fine-grained PAT and Classic PAT access settings. Enterprise access modes are `ALLOW_ORGS_CONFIGURE`, `RESTRICT`, and `ALLOW`. Organization access mode applies only when Enterprise delegates configuration; Enterprise `RESTRICT` and `ALLOW` cannot be overridden. Public resources retain the documented PAT access exception, but this does not grant write permission or bypass IPL/Gateway checks.

Fine-grained PAT approval uses Enterprise modes `ALLOW_ORGS_TO_CONFIGURE`, `REQUIRE_APPROVAL`, and `DISABLE_APPROVAL`. The delegated mode follows Organization `REQUIRE_ADMIN_APPROVAL` or `DO_NOT_REQUIRE_APPROVAL`. Public-resource reads do not require Organization approval. Organization-owner-created Fine-grained PATs are automatically approved under Organization policy. Classic PAT approval is NOT_APPLICABLE; G1-M02 restriction still applies.

Missing/unknown private-resource policy evidence or verification timeout is DENY. GitHub Enterprise and IPL decisions remain separate records.

## 11. Token lifecycle adapter correction

| Credential type | External lifetime rule | Evidence source | Internal IPL rule |
|---|---|---|---|
| Fine-grained PAT | Default maximum 366 days; stricter configured maximum applies | PAT expiry evidence and Enterprise policy snapshot | Independent IPL maximum age and warning |
| Classic PAT | No default expiry; configured Enterprise/Organization maximum applies | PAT expiry evidence if configured, plus explicit policy snapshot | Independent IPL maximum age |
| GitHub App installation token | Token-specific expiry | App token creation response `expires_at` | App adapter check; not a PAT header |

## 12. Test and runtime boundary

New Gate 1 suites are deterministic reference policy/schema tests. They do not invoke production Gate 1 components, live Enterprise policy endpoints, a real credential resolver, or a GitHub executor. Runtime Implementation Acceptance remains separate and blocked until production integration and instrumented non-invocation tests exist.
