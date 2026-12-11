# Gate 1 Runtime Test and Acceptance Plan

**Version:** 1.0.0  
**Status:** Implementation-stage verification contract — not an acceptance approval  
**Baseline:** Gate 1 specification consolidation merged at `ac263c7037704133dae762c0673287749831ac6f`  
**Rule:** Specification CI PASS ≠ Independent ACCEPT ≠ Production Runtime Enforcement PASS

## 1. Purpose and scope

This plan introduces a dedicated CI lane for runtime-component tests of the existing GitHub credential policy/provider and installation-token cache. It establishes evidence requirements and explicit acceptance boundaries for Gate A, Gate B and Gate C.

The tests invoke repository implementation code with deterministic fakes. They do not call GitHub Enterprise, validate a live PAT, resolve a real operating-system secret, invoke a production GitHub executor, or prove that every external tool call is routed through IPL and the Tool Governance Gateway.

## 2. Gate definitions

| Gate | Objective | Required evidence | Pass condition | Current decision |
|---|---|---|---|---|
| A — Independent Specification Review | Independent reviewer checks completeness, consistency, threat boundaries and test traceability | Reviewer identity, submitted review state, reviewed head SHA, findings/disposition | Formal independent `ACCEPT` on exact PR head; no unresolved blocking finding | PENDING |
| B — Production Runtime Verification | Prove actual deployed runtime enforces identity, policy, approval, scope, pre-execution denial and response validation | Exact deployment/build identity; integration test evidence; sanitized audit traces; positive and negative tests; environment and policy provenance | All mandatory runtime scenarios pass against the intended production-equivalent environment | NOT PROVEN |
| C — Independent Runtime Acceptance | Independent reviewer evaluates Gate B evidence and residual risks | Gate A outcome, Gate B evidence bundle, exact commit/build digest, reviewer disposition | Formal independent `ACCEPT` tied to the exact runtime build and evidence bundle | BLOCKED |

Gate A, B and C are independent decisions. Passing this repository's component-test CI lane is not a substitute for any gate.

## 3. Component tests introduced by this change

Target file: `tests/test_gate1_runtime_acceptance.py`

| Test scenario | Runtime property | Required assertion |
|---|---|---|
| Verified matching request | Existing provider path | Secret lookup occurs exactly once after ALLOW |
| Unverified identity | Fail-closed identity evidence handling | Secret lookup count remains zero |
| Unauthorized actor | Actor-to-credential authorization | Secret lookup count remains zero |
| Missing permission | Least privilege | Secret lookup count remains zero |
| Wrong repository evidence | Resource binding | Secret lookup count remains zero |
| Wrong endpoint path | Exact operation contract | Secret lookup count remains zero |
| Credential metadata scope mismatch | Metadata/evidence/target consistency | Secret lookup count remains zero |
| Installation token permission and expiry | Ephemeral token cache | Insufficient permission and expired token are rejected |
| Installation token repository isolation | Resource isolation | Token cannot be read under another repository key |

These tests exercise existing `GitHubCredentialProvider`, `GitHubCredentialPolicy`, `GitHubEndpointRegistry`, `CredentialMetadata` and `InstallationTokenCache` code. The secret store is a recording fake; no secret value is written to repository artifacts.

## 4. CI evidence contract

Workflow: `.github/workflows/gate1-runtime-component-tests.yml`

Required outputs:
- JUnit XML from the dedicated runtime component suite.
- JSON evidence manifest containing workflow source SHA, run ID, test scope and result.
- Artifact name bound to GitHub run ID and attempt.
- Read-only repository permission; no write token or production secret.
- Evidence upload with explicit failure if expected files are absent.

Evidence validity requires:
1. workflow conclusion is `success`;
2. JUnit XML exists and is non-empty;
3. evidence manifest source SHA equals the tested commit SHA;
4. test scope is exactly identified as component-level/fake-backed;
5. artifact is downloadable and associated with the same workflow run.

A passing artifact proves only the tests described in that artifact ran successfully on the recorded commit.

## 5. Production Runtime Verification backlog (Gate B)

The following are mandatory before claiming production runtime enforcement:

- **B01 Identity provenance:** real OIDC/workload identity or supported GitHub authentication context; issuer, audience, subject, freshness, actor resolution and revocation behavior verified.
- **B02 Enterprise PAT policy:** live authoritative Fine-grained and Classic PAT policy evidence; unknown, stale, timeout and contradictory policy must deny.
- **B03 PAT lifecycle:** actual credential subtype, expiry source, maximum age, warning and revocation evidence.
- **B04 Approval:** GitHub PAT approval and IPL operation approval tested independently; pending/rejected/expired/replayed/wrong-scope approval cannot execute.
- **B05 Shared scope binding:** immutable repository ID plus owner/name, principal, credential, endpoint and permission binding; cross-repository negative tests.
- **B06 Gateway execution boundary:** instrumented proof that DENY/ESCALATE/MODIFY-without-revalidation causes zero secret resolutions and zero executor invocations.
- **B07 Response validation:** malformed, mismatched-resource, wrong-ref/SHA and failed postcondition responses cannot advance application state or report success.
- **B08 Audit integrity:** non-secret audit records bound to request digest, policy version, decision, actor, resource, trace ID, executor outcome and timestamps.
- **B09 Deployment binding:** tested source SHA, immutable build/image digest, configuration/policy version and production-equivalent environment are linked.
- **B10 Operational resilience:** timeout, provider outage, policy-fetch failure, audit persistence failure, retry/idempotency and recovery are tested fail-closed.

Each B item requires positive and negative tests, evidence references, expected reason codes, and a result tied to the exact build. Synthetic evidence alone is insufficient.

## 6. Acceptance criteria

### Gate A — independent specification review
- [ ] Reviewer is independent of the implementation author.
- [ ] Formal GitHub review is submitted on the exact PR head SHA.
- [ ] Review explicitly evaluates G1-M01, G1-M02, G1-M03, G1-M04 and G1-C01.
- [ ] Review checks requirement → test → evidence traceability.
- [ ] No unresolved blocking findings remain.
- [ ] Recorded disposition is `ACCEPT`; a conversation comment is not a review submission.

### Gate B — production runtime verification
- [ ] All B01–B10 requirements have implementation and integration evidence.
- [ ] Evidence comes from the intended production-equivalent runtime, not reference-only tests.
- [ ] Denied/escalated operations prove zero credential resolution and zero executor invocation.
- [ ] Response validation and state non-advancement are instrumented and verified.
- [ ] Audit evidence is non-secret, integrity-protected and exact-build-bound.
- [ ] All mandatory tests pass on the exact immutable build.
- [ ] Runtime verification is independently reproducible.

### Gate C — independent runtime acceptance
- [ ] Gate A is ACCEPT.
- [ ] Gate B is fully proven.
- [ ] Independent reviewer inspects the exact build digest and complete evidence bundle.
- [ ] All blocking findings are closed and residual risks are documented.
- [ ] Formal independent disposition is ACCEPT.
- [ ] Production activation remains separately authorized by the designated human authority.

## 7. Fail-closed state machine

| Condition | Gate state | Implementation/activation consequence |
|---|---|---|
| Evidence missing, stale, incomplete or SHA mismatch | UNKNOWN / NOT PROVEN | HOLD |
| Component CI passes only | Component tests PASS; A/B/C unchanged | HOLD |
| Gate A formal ACCEPT only | A = PASS; B = NOT PROVEN; C = BLOCKED | No production activation |
| Gate B evidence complete but no independent C review | B = PASS; C = PENDING | No production activation |
| Gate C independent ACCEPT | C = ACCEPT | Eligible for separate human activation authorization |
| Any mandatory test fails or reviewer rejects | FAIL / REJECT | DENY progression; remediate on a new commit |

## 8. Explicit non-claims

This change does not:
- implement missing production identity verification, Enterprise PAT policy retrieval, approval execution or a complete GitHub Gateway;
- provision or configure GitHub Enterprise;
- use real credentials or make external GitHub API calls in runtime tests;
- establish independent reviewer ACCEPT;
- establish production runtime enforcement PASS;
- authorize merge, deployment or production activation.

**Initial status:** Gate A = PENDING; Gate B = NOT PROVEN; Gate C = BLOCKED. Runtime implementation acceptance and production activation remain NOT APPROVED / NOT AUTHORIZED until their separate criteria are met.
