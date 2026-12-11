# ADR-001 — Gate 1 Identity Governance Architecture

- **Status:** Proposed — consolidated mapping; pending independent review
- **Date:** 2026-12-11
- **Scope:** Four Gate 1 primary modules plus the shared G1-C01 credential/resource-scope control
- **Related plan:** PR #7, WP0 (repository audit and contract baseline)
- **Decision owner:** To be assigned

## 1. Context

The repository's current GitHub credential implementation provides several reusable controls, but it is not yet a complete GitHub operation gateway.

The inspected integration baseline contains:

| Path | Observed responsibility | Boundary / limitation |
|---|---|---|
| `integrations/github/endpoint_validator.py` | Immutable REST/GraphQL endpoint contracts and exact-ID registry | Defines operation metadata; does not execute GitHub requests |
| `integrations/github/credential_provider.py` | Credential request/evidence policy, secret resolution after local ALLOW, installation-token cache | Its policy is a credential-use gate; it is not the system-wide IPL decision engine |
| `integrations/secrets/linux_secret_service.py` | Secret Service metadata and secret-byte storage/retrieval | Secret persistence only; metadata is not identity or permission evidence |
| `integrations/git/credential_helper.py` | Git credential protocol adapter; remote parsing; delegates to injected provider/context resolver | Runtime bootstrap and IPL/Gateway-backed resolver are not included |
| `ipl/governance.py` | Model-provider allowlist and ALLOW/DENY/MODIFY/ESCALATE decision type | Current implementation is model-route-specific, not GitHub-operation policy |
| `orchestration/model_router.py` | Authorizes model route before provider dispatch | Not a general stateful GitHub operation orchestrator |
| `tests/test_git_credential_helper.py` | Git helper protocol, remote validation, scope mismatch, and secret-handling tests | Does not establish full Gate 1 or live GitHub permission coverage |
| `requirements-ci.txt` | Pinned pytest toolchain | Dependency lock evidence only |

The WP0 source inspection was performed against PR #7's integration lineage, including PR #6's feature branch. This ADR records observed interfaces; it does not assert that a live GitHub identity, Enterprise, or permission check has been performed.

## 2. Decision

Establish **Gate 1 — GitHub Identity Governance** as a domain-specific enforcement boundary integrated into the IPL-governed execution path:

`Application / Agent → IPL Decision → Stateful Orchestrator → Tool Governance Gateway → Gate 1 → GitHub execution adapter`

Gate 1 validates identity and credential/resource constraints for a proposed GitHub operation. It does not replace IPL authority, the Orchestrator, or the Gateway.

### 2.1 Canonical Gate 1 modules and shared control

The authoritative mapping is CANONICAL-MODULE-MAP.md. Exactly four primary modules are defined:

- **G1-M01 — Identity Validation:** derive the effective actor only from trusted, verified authentication context and independently verified GitHub identity evidence.
- **G1-M02 — PAT Access Restriction:** enforce GitHub Enterprise PAT access policy and IPL-owned PAT-specific credential/permission policy. External and internal decisions remain separately attributable.
- **G1-M03 — PAT Lifecycle Governance:** validate PAT expiry evidence and IPL lifecycle requirements. GitHub App installation-token expiry is handled by its type-specific credential adapter, not by treating the App token as a PAT.
- **G1-M04 — Approval Governance:** independently validate GitHub Fine-grained PAT approval and IPL operation-level human approval where applicable.

**Shared control G1-C01 — Credential & Resource Scope Binding** applies across PAT and GitHub App credential types. It validates exact principal/credential/resource/operation binding. It is not a fifth primary module and MUST NOT be placed under PAT-only G1-M02.

Repository-scope cases TC-G1-06 and TC-G1-07 are assigned to G1-C01 while retaining their stable test IDs.

### 2.2 Identity trust boundary

A caller-supplied identity header, request field, Git remote, Git configuration value, credential metadata record, or possession of a token is not proof of the authenticated principal.

The principal used by Gate 1 must be derived from a trusted, verified authentication context. The verifier must validate the relevant issuer, subject, audience, freshness, and scope before producing a principal assertion. If that evidence is absent, malformed, stale, contradictory, or unverifiable, the operation is denied or escalated according to policy; it is never inferred from caller input.

### 2.3 Authorization and credential ordering

1. Validate request shape and trusted workload/actor authentication context.
2. Bind the actor to the exact owner/repository and registered operation.
3. Validate credential type, permission evidence, and token lifecycle evidence.
4. Obtain the IPL governance decision.
5. Resolve secret material only after an explicit ALLOW.
6. Execute only through a registered GitHub operation adapter.
7. Validate the response and resulting resource identity before reporting success or advancing state.
8. Persist non-secret decision and verification evidence.

The existing credential provider's local ALLOW is necessary for its own resolution boundary; it is not a substitute for the system-wide IPL/Gateway authorization decision.

## 3. Alternatives considered

| Alternative | Assessment |
|---|---|
| Treat PAT possession or a caller identity header as identity proof | Rejected: caller-controlled data is not verified authentication evidence |
| Put all GitHub policy inside `ipl/governance.py` | Rejected: current public interface is model-route-specific; WP0 requires additive boundaries and interface preservation |
| Let the credential provider become the Gateway | Rejected: credential resolution is narrower than request governance, execution orchestration, response validation, and audit |
| Duplicate durable credential storage inside Gate 1 | Rejected: reuse `LinuxSecretServiceAdapter` and the existing provider |
| Allow each external adapter to call GitHub directly | Rejected: bypasses centralized IPL decision and Gateway enforcement |

## 4. Consequences

### Positive
- Establishes a clear separation between centralized IPL authority and distributed domain enforcement.
- Reuses existing endpoint, credential-provider, and Secret Service interfaces.
- Makes identity, permission, resource scope, and lifecycle evidence independently testable.
- Preserves the fail-closed rule: unknown or unverified is not permission.

### Costs / limitations
- A trusted authentication-context verifier and a runtime IPL/Gateway bootstrap remain to be implemented.
- Existing tests do not prove live GitHub identity or repository permissions.
- The supplied Gate 1 source file is incomplete: it contains an `<!-- ... existing code ... -->` placeholder and only a visible test matrix. Requirements not present in that visible source remain unconfirmed.
- Baseline full regression was not run as part of this documentation-only audit.

## 5. Guardrails

- Preserve `ipl/governance.py` and `orchestration/model_router.py` public interfaces unless a separately reviewed ADR approves a change.
- Never resolve credentials before the system-wide IPL/Gateway ALLOW.
- Never treat credential metadata as credential identity/permission evidence.
- Never infer repository access from Enterprise or App installation alone.
- Keep tokens, private keys, and secret values out of source, logs, traces, serialized contracts, and CI artifacts.
- No direct `main` writes, force-push, deletion, ruleset bypass, live production write, or deployment is authorized by this ADR.
- This ADR is a proposed architecture decision; it is not implementation or production-activation evidence.

## 6. Open decisions

1. Select and document the trusted runtime authentication mechanism and verifier interface.
2. Verify authoritative GitHub API evidence sources for PAT permissions, Enterprise PAT policy, PAT expiry, Fine-grained PAT approval, and App installation repository selection.
3. Finalize the PAT permission allowlist/denylist and approval-gated operation registry.
4. Define the credential-type-specific expiry adapter for GitHub App installation tokens.
5. Finalize the canonical reason-code registry and evidence schema before runtime implementation.

The four-module mapping and G1-C01 shared-control boundary are resolved by this ADR and CANONICAL-MODULE-MAP.md. They are no longer open decisions.
## 7. Specification correction decision — version 1.1.0

The Enterprise PAT policy, approval, lifecycle, and evidence contracts are enumerated in the canonical map, component specification, decision contract, test specification, and traceability matrix. Fine-grained PAT and Classic PAT access restrictions are independent policy settings. Enterprise access modes are `ALLOW_ORGS_CONFIGURE`, `RESTRICT`, and `ALLOW`; only the delegated mode uses Organization override. Enterprise `RESTRICT` and `ALLOW` cannot be overridden by an Organization. The documented public-resource exception does not grant write permission or bypass IPL/Gateway checks.

Fine-grained PAT approval uses Enterprise modes `ALLOW_ORGS_TO_CONFIGURE`, `REQUIRE_APPROVAL`, and `DISABLE_APPROVAL`; delegated mode follows Organization approval requirements. Public-resource reads do not require Organization approval. Organization-owner-created fine-grained PATs are automatically approved under Organization policy. Classic PAT approval is NOT_APPLICABLE while G1-M02 access restriction remains active.

Fine-grained PAT uses the 366-day default maximum lifetime unless a stricter configured maximum applies. Classic PAT has no default expiry requirement unless an Enterprise/Organization maximum is configured. IPL maximum age is a separate internal control. GitHub App installation-token `expires_at` is validated only by its own adapter.

The additional executable suites are reference policy/schema tests, not production Gate 1 runtime. They do not confer Runtime Implementation Acceptance, merge authorization, or production activation.
