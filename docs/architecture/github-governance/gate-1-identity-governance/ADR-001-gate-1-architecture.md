# ADR-001 — Gate 1 Identity Governance Architecture

- **Status:** Proposed — pending review
- **Date:** 2026-12-11
- **Scope:** GitHub credential identity, access restriction, repository scope, and token lifecycle governance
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

### 2.1 Gate 1 modules

Use the module identifiers present in the supplied Gate 1 test matrix:

- **G1-M01 — Identity Validation / Resolution:** validate the token or installation identity using an approved GitHub verification operation; resolve the actor from verified evidence.
- **G1-M02 — PAT Access Restriction:** enforce credential-type policy and reject disallowed or over-privileged PAT scope.
- **G1-M03 — Repository Access Governance:** bind verified credential access to the exact target owner/repository.
- **G1-M04 — Token Lifecycle Governance:** require expiry evidence, reject non-expiring tokens, and emit a near-expiry warning/audit event.

The supplied test matrix does not define an independent Approval Governance module. Any approval/HITL workflow must be specified as a separate requirement and must not be silently represented as covered by G1-M01 through G1-M04.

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
2. Define authoritative evidence sources for PAT scopes, App installation permissions, repository selection, and token expiry.
3. Define stable Gate 1 reason codes and the interface to IPL's ALLOW/DENY/MODIFY/ESCALATE decision.
4. Decide whether approval governance is a separate Gate 1 module or a shared HITL control, with an explicit requirement and test set.
5. Recover the complete Gate 1 source specification before declaring its requirements fully baselined.
