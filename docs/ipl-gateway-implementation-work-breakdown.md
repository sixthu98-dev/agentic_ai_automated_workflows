# IPL / Tool Governance Gateway — Implementation Work Breakdown

**Document ID:** IPL-GATEWAY-WBS  
**Version:** 1.0.0  
**Architecture source:** IPL-GHE-EMU-RUNBOOK v1.0.0 and Enterprise GitHub Identity Governance v1.4.x  
**Target repository:** sixthu98-dev/agentic_ai_automated_workflows  
**Delivery mode:** Feature branches only; fail-closed; no main writes  
**Status:** Approved implementation plan; production activation not authorized

## 1. Objective

Implement a governed GitHub operation path in which IPL makes the policy/risk decision and the Orchestrator-integrated Tool Governance Gateway enforces pre-execution authorization and post-execution response validation.

Required request lifecycle:

Incoming operation → workload/identity validation → owner/repository binding → operation/permission contract validation → branch/expected-SHA validation → IPL decision → credential resolution → GitHub API execution → response validation → evidence integrity validation → audit/state persistence.

The Gateway is not an Agent, does not replace IPL, and must not treat token possession as authorization. Every external GitHub operation must pass this path.

## 2. Non-negotiable architecture constraints

1. IPL is the system-wide Intelligence and Governance substrate; it is not an agent-loop node.
2. Database is persistence substrate, not Memory, Knowledge, Evidence, or State.
3. External API/MCP/GitHub calls are blocked until IPL and Gateway pre-execution checks pass.
4. Decision outcomes are ALLOW, DENY, MODIFY, or ESCALATE. Unknown is DENY.
5. Credential resolution occurs only after ALLOW; verified credential evidence is separate from credential metadata.
6. Response validation runs after execution and before success is reported or state is advanced.
7. main write, force-push, deletion, and bypass are denied; feature/audit branches only.
8. Preserve existing public interfaces, especially ipl/governance.py and orchestration/model_router.py. Add adapters/contracts rather than broad refactors.
9. No secrets in source, logs, traces, Git config, command arguments, environment dumps, or CI artifacts.
10. Enterprise-specific modules remain dormant until Enterprise ownership, entitlements, IdP, installation, and server-side controls are verified.

## 3. Work packages

### WP0 — Repository audit and contract baseline
Tasks:
- [ ] Audit current IPL, Orchestrator, GitHub credential provider, Git Credential Helper, Secret Service adapter, CI gates, and evidence contracts.
- [ ] Record public interfaces, dependency graph, call sites, and current tests.
- [ ] Verify current branch/base SHA and open stacked PR dependencies.
- [ ] Produce an Architecture Decision Record for additive module boundaries.
- [ ] Identify existing responsibilities to reuse; do not duplicate credential storage or model governance.

Acceptance:
- Audit report lists exact paths/interfaces and test coverage.
- No source changes in the audit commit.
- Baseline test suite passes or pre-existing failures are documented.

### WP1 — Canonical request and resource contracts
Tasks:
- [ ] Define immutable GitHubOperationRequest with request ID, actor/workload identity reference, resource owner, repository ID/name, operation contract ID, HTTP method or GraphQL operation, branch/ref, expected SHA, payload digest, policy version, and trace context.
- [ ] Separate identity, credential metadata, credential evidence, authorization decision, execution result, and evidence record types.
- [ ] Validate canonical identifiers and reject missing, malformed, duplicate, or contradictory fields.
- [ ] Define exact owner/repository binding; repository ID and full name must agree.
- [ ] Define separate registries for REST endpoint contracts and GraphQL operation contracts.

Acceptance:
- Schema/contract tests cover valid, missing, malformed, wrong-owner, wrong-repository, and unknown-operation cases.
- No raw token or private-key field exists in serializable request/evidence types.

### WP2 — Identity and workload verification adapter
Tasks:
- [ ] Define a verifier interface for runtime workload identity and IdP subject binding.
- [ ] Validate issuer, subject, audience, tenant/enterprise binding, actor status, and identity freshness.
- [ ] Bind the verified principal to the exact permitted organization/repository scope.
- [ ] Treat unavailable identity provider, unknown principal, stale assertion, or claim mismatch as DENY.
- [ ] Keep provider-specific OIDC/SAML validation outside the policy decision object behind a testable adapter.

Acceptance:
- Positive tests for approved workload identity and actor.
- Negative tests for unknown subject, wrong issuer/audience, expired assertion, wrong tenant/enterprise, and missing evidence.
- No live Enterprise dependency in unit tests.

### WP3 — Resource ownership and permission evidence
Tasks:
- [ ] Verify Enterprise ID, organization ID, repository ID, and repository full name.
- [ ] Verify GitHub App ID and installation ID against an approved registry.
- [ ] Verify installation repository selection and permission subset.
- [ ] Validate token expiry and credential owner/principal binding using separately verified evidence.
- [ ] Reject Enterprise App installation as proof of organization/repository access.
- [ ] Keep live GitHub identity/permission verification as a separate governed adapter contract; do not manufacture evidence locally.

Acceptance:
- Wrong owner/repository/installation and missing permission evidence fail closed.
- Evidence source, timestamp, scope, and verifier identity are traceable.
- Credential metadata alone never satisfies permission validation.

### WP4 — IPL policy and risk decision
Tasks:
- [ ] Add GitHub operation policy evaluation without changing existing model-provider policy interface.
- [ ] Evaluate actor, identity domain, owner/repository, operation, method, branch, expected SHA, permission manifest, risk, reversibility, and policy version.
- [ ] Return ALLOW / DENY / MODIFY / ESCALATE with stable reason codes and decision evidence.
- [ ] Deny main writes, force-push, branch deletion, ruleset bypass, unknown operations, and unregistered endpoints.
- [ ] Implement MODIFY only as an explicit narrowed request followed by full re-evaluation.
- [ ] Route exception or human-authority cases to ESCALATE; no implicit auto-approval.

Acceptance:
- Deterministic policy tests for every decision outcome.
- Unknown/ambiguous data yields DENY.
- Decision evidence is bound to request digest and policy version.

### WP5 — Tool Governance Gateway
Tasks:
- [ ] Implement a Gateway entrypoint that accepts only canonical requests.
- [ ] Enforce ordered preflight: identity → resource binding → operation contract → permission evidence → branch/SHA → IPL decision.
- [ ] Prevent executor and credential resolver access before ALLOW.
- [ ] Enforce idempotency and request replay controls.
- [ ] Apply timeouts, bounded payloads, and safe error mapping.
- [ ] Provide explicit escalation result without executing the external operation.
- [ ] Emit an auditable decision record for ALLOW/DENY/MODIFY/ESCALATE.

Acceptance:
- Instrumented tests prove no credential resolver/executor invocation for DENY or ESCALATE.
- Replayed, stale-SHA, malformed, and out-of-scope requests are rejected.
- Gateway has no main bypass path.

### WP6 — Governed credential resolution
Tasks:
- [ ] Reuse GitHubCredentialProvider and LinuxSecretServiceAdapter contracts.
- [ ] Resolve a credential only after Gateway preflight and IPL ALLOW.
- [ ] Prefer GitHub App installation tokens for workload automation; use approved PAT only as governed fallback.
- [ ] Validate credential ID, principal, owner/repository, permission subset, issue/expiry, policy version, and Secret Manager reference.
- [ ] Keep installation tokens memory-only and expiry-checked.
- [ ] Sanitize errors and exclude secrets from repr, logs, traces, and evidence.
- [ ] Keep Git helper runtime bootstrap separate from this package until the governed resolver can be injected safely.

Acceptance:
- Secret resolver is never called before ALLOW.
- Wrong-scope, expired, missing, ambiguous, or unverified credentials fail closed.
- Secret leakage tests cover exceptions, repr, logs, and serialized evidence.

### WP7 — GitHub execution adapters
Tasks:
- [ ] Define a narrow executor interface consuming only an authorized request and short-lived credential handle.
- [ ] Implement endpoint-specific REST adapters against registered contracts.
- [ ] Implement GraphQL adapters as separately registered operations.
- [ ] Set Accept: application/vnd.github+json and X-GitHub-Api-Version: 2026-03-10 for GitHub.com REST calls, subject to deployment-time version verification.
- [ ] Use verified GHE.com API base URL for data-resident deployments; never hard-code api.github.com for GHE.com.
- [ ] Recheck resource scope immediately before execution.
- [ ] Never execute arbitrary URLs or caller-supplied endpoint paths.

Acceptance:
- Mock transport tests assert exact method, URL, API version, headers, owner/repository, and payload digest.
- Unregistered method/path/GraphQL operation cannot execute.
- No live write test is enabled in ordinary CI.

### WP8 — Response validation and state transition
Tasks:
- [ ] Validate HTTP status, response schema, resource identity, owner/repository, returned ref/SHA, and expected postcondition.
- [ ] Distinguish transport success from business-operation success.
- [ ] Reject partial, contradictory, stale, or wrong-resource responses.
- [ ] Update run/agent state only after response and evidence validation.
- [ ] Represent external side effects and uncertain outcomes explicitly; do not blindly retry non-idempotent writes.

Acceptance:
- Tests cover success, API error, malformed body, wrong repository, unexpected SHA, timeout, and ambiguous side-effect outcomes.
- State transition is blocked when response validation fails.

### WP9 — Evidence, audit, and persistence
Tasks:
- [ ] Produce verification-report.json, governance-decision-evidence.json, gateway-execution-audit.json, and credential-scope-verification.json.
- [ ] Bind records to repository ID/full name, commit/base/head SHA, workflow run ID, policy ID/version, identity domain/principal, credential ID, trace ID, timestamp, and SHA-256.
- [ ] Use canonical serialization and integrity validation before persistence.
- [ ] Persist event/audit/state through repository interfaces; database remains persistence substrate.
- [ ] Exclude token values, private keys, SCIM credentials, and actual detected secrets.
- [ ] Reject stale, malformed, missing, or wrong-target evidence.

Acceptance:
- Evidence tamper, stale commit, wrong repository, missing fields, and digest mismatch tests fail closed.
- Audit records are append-only or versioned according to the existing repository contract.
- No sensitive value appears in artifacts.

### WP10 — CI, negative testing, and release gates
Tasks:
- [ ] Add focused unit/contract tests for every work package.
- [ ] Add negative tests: unknown identity, wrong owner, wrong repository, expired/missing credential, wrong installation, missing permission, audit adapter write attempt, main write, force-push, deletion, bypass, stale SHA, unregistered operation, invalid response, and tampered evidence.
- [ ] Run full regression with Python 3.12.
- [ ] Produce JUnit XML and aggregate verification report.
- [ ] Bind required gates to exact commit and workflow run.
- [ ] Keep CI fail-closed; no placeholder PASS values.
- [ ] Require PR review and CI evidence before merge.

Acceptance:
- Focused, negative, and full regression suites pass.
- JUnit and verification-report evidence are present and commit-bound.
- No main writes; feature branch and draft PR only until review gates pass.

### WP11 — Enterprise adapter activation (conditional)
Tasks:
- [ ] Verify Enterprise and organization IDs, EMU SSO/SCIM, App installation, credential registry, Secret Manager federation, and server-side rulesets.
- [ ] Verify Code Security, Dependency Graph, license compliance, and Secret Protection entitlements separately.
- [ ] Run read-only live contract checks first.
- [ ] Enable only the exact verified adapter scope after human approval.
- [ ] Keep license compliance and delegated bypass modules dormant if entitlement or reviewer authority is unverified.
- [ ] Record rollback/disable procedure and activation evidence.

Acceptance:
- All applicable Enterprise Provisioning Checklist gates P0-P9 have PASS evidence.
- Human activation approval exists.
- No broad or implicit permission expansion.

## 4. Dependency order and delivery milestones

| Milestone | Work packages | Deliverable | Gate |
|---|---|---|---|
| M0 — Baseline audit | WP0 | Audit + ADR | Existing contracts understood |
| M1 — Contracts | WP1 | Request/resource/evidence schemas | Contract tests pass |
| M2 — Identity and policy | WP2-WP4 | Verified identity, resource binding, IPL decision | Negative tests pass |
| M3 — Gateway and credentials | WP5-WP6 | Preflight gateway and governed resolver | No resolution before ALLOW |
| M4 — Execution and validation | WP7-WP8 | REST/GraphQL adapters and response validator | Mock transport tests pass |
| M5 — Evidence and CI | WP9-WP10 | Integrity-bound evidence and CI gates | Full regression + JUnit pass |
| M6 — Conditional activation | WP11 | Restricted live adapter activation | Provisioning gates + human approval |

Do not start M3 before M1/M2 contracts are accepted. Do not enable WP7/WP8 execution before Gateway authorization and response validation are enforced. Do not activate M6 while Enterprise prerequisites remain pending.

## 5. Suggested additive module boundaries

Names are proposed boundaries, not claims that these files already exist:

- integrations/github/contracts.py — endpoint and operation contracts
- integrations/github/identity_verifier.py — workload/IdP evidence adapter
- integrations/github/resource_verifier.py — Enterprise/org/repository/App installation binding
- ipl/github_policy.py — GitHub operation policy and risk decision
- gateway/github_tool_gateway.py — ordered preflight and execution orchestration
- integrations/github/credential_resolver.py — governed adapter over existing credential provider
- integrations/github/rest_executor.py — contract-bound REST execution
- integrations/github/graphql_executor.py — registered GraphQL operation execution
- integrations/github/response_validator.py — response and postcondition validation
- evidence/github_evidence.py — canonical evidence records and integrity checks

Preserve existing integrations/github/credential_provider.py, integrations/git/credential_helper.py, integrations/secrets/linux_secret_service.py, ipl/governance.py, and orchestration/model_router.py interfaces unless an independently reviewed ADR proves an additive adapter insufficient.

## 6. Branch, PR, and evidence policy

- Work only on a named feature branch derived from the verified current integration baseline.
- Keep main read-only; never create a direct main commit.
- Audit first; implementation commits must be small and contract-preserving.
- Keep enterprise configuration and live write operations out of CI.
- CI evidence must be generated before PR review/merge.
- Preserve stacked PR dependency order; do not retarget/rebase a dependent PR until its base PR is merged.
- No merge or deployment is implied by approval of this plan.

## 7. Current implementation boundary

Existing repository code includes a fail-closed GitHub credential policy/provider, Linux Secret Service adapter, and Git credential-helper protocol adapter. The helper still requires a deployment-owned runtime bootstrap that injects an IPL/Gateway-backed authorization-context resolver. Existing CI uses fakes and does not prove live GNOME Keyring, live GitHub identity/permissions, or Enterprise provisioning.

Therefore the next implementation should begin with WP0 read-only audit and WP1 contract definition. It must not claim live Enterprise readiness or register a standalone Git helper command before the governed runtime bootstrap exists.

**Plan approval is not production activation.**
