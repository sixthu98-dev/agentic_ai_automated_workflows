# Gate 1 — Identity Governance Component Specification

- **Status:** Draft — WP0/WP1 baseline
- **Version:** 0.1.0
- **Parent:** IPL / Tool Governance Gateway
- **Scope:** GitHub identity validation, PAT restriction, repository access, and token lifecycle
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
  + G1-M03 Repository Access Governance
  + G1-M04 Token Lifecycle Governance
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
| Authentication Context Verifier | Validate trusted issuer, subject, audience, freshness, tenant/workload binding | Authentication assertion and verifier configuration | Verified principal evidence or failure |
| G1-M01 Identity Validation | Resolve User/Bot actor from verified GitHub identity evidence | Verified principal and GitHub verification result | Resolved actor identity |
| G1-M02 PAT Access Restriction | Enforce allowed credential type and least-privilege scope | Credential type and verified permission evidence | Pass/deny with reason code |
| G1-M03 Repository Access Governance | Match verified owner/repository scope to requested target | Verified repository evidence and canonical target | Pass/deny with scope result |
| G1-M04 Token Lifecycle Governance | Validate expiry and lifecycle metadata; issue near-expiry warning | Verified expiry evidence and policy threshold | Pass/deny/warning and audit event |
| IPL Decision Interface | Apply system-wide goal, context, policy, risk, and safety decision | Canonical request plus Gate 1 evidence | ALLOW / DENY / MODIFY / ESCALATE |
| Tool Governance Gateway | Enforce ordered checks, credential-resolution boundary, execution, and response validation | Request and governance results | Execution result and validated evidence |

## 4. Module requirements

### G1-M01 — Identity Validation / Resolution

- GitHub App installation identity and user identity must be distinguished.
- For the source matrix's App case, a valid installation token resolves to `actor_type=Bot` and an App bot login; the specified test says not to call the `/user` API for that case.
- For the source matrix's fine-grained PAT case, a valid user token resolves to `actor_type=User` and the verified username.
- Invalid or revoked credentials must fail with a G1-M01 error.
- The principal must come from verified authentication evidence, never from a caller-supplied `X-IPL-Credential-Principal` or equivalent header.

### G1-M02 — PAT Access Restriction

- Enforce explicit policy for classic PAT use; the supplied test matrix uses `allow_classic_pat=False`.
- Reject over-privileged scopes, including the source examples `delete_repo` and `admin:org`.
- Permission checks must use verified permission evidence, not a caller's assertion or stored metadata alone.
- Unknown credential type or unknown scope is denied.

### G1-M03 — Repository Access Governance

- Bind credential evidence to the exact target owner and repository.
- A credential scoped to `repo-A` must not authorize an operation against `repo-B`.
- A positive App installation case must still prove that the requested repository is the repository selected/authorized by the installation.
- Repository identifiers and names must be consistent; missing or contradictory scope evidence is denied.

### G1-M04 — Token Lifecycle Governance

- Require a verifiable token expiry value/header; the source matrix names `GitHub-Authentication-Token-Expiration`.
- Reject a missing expiry value as a non-expiring/unknown-lifecycle condition.
- Apply the source's example warning threshold of less than seven days.
- A near-expiry token may pass the access check with a warning and an audit record, as stated by TC-G1-09.
- The expiry evidence source and observation time must be retained without storing the token value.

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
