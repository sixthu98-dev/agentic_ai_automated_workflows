# WorkOS SSO Runtime Test Specification

- **Document ID:** TST-SSO-001
- **Version:** 1.0.0
- **Status:** TEST DESIGN COMPLETE — NOT EXECUTED
- **Related Architecture:** ARD-SSO-001 v1.0.1
- **Review Record:** REV-SSO-001
- **Test Domain:** Identity & Authentication Integration
- **Test IDs:** SSO-001 through SSO-020
- **Date:** 2026-12-11

## 1. Purpose

This document converts the WorkOS SSO architecture/security requirements into an implementation-ready runtime test design. It defines test levels, controlled fixtures, setup, execution, assertions, and evidence expectations.

**This is a test specification, not executable test code.** No SSO runtime implementation or automated test suite is claimed to exist or have been executed.

## 2. Scope and Test Objectives

Verify that the implementation:

- Generates a secure per-login authorization transaction.
- Correlates every callback with the initiating browser session.
- Rejects missing, invalid, expired, cross-session, and replayed state.
- Validates the WorkOS organization against trusted tenant configuration.
- Prevents cross-user and cross-tenant session/identity leakage.
- Creates an application session only after successful external identity validation.
- Separates authentication from resource authorization.
- Handles provider, network, and session-store failures without granting access.
- Produces attributable, redacted, reproducible CI evidence.

## 3. Normative References

- ARD-SSO-001 v1.0.1 — WorkOS SSO Architecture & Runtime Acceptance Specification.
- REV-SSO-001 — WorkOS SSO Specification Review Record.
- The exact WorkOS Node.js SDK API reference matching the version pinned by the future implementation lockfile.
- The selected WorkOS standalone SSO guide and callback/profile reference for the chosen integration mode.

Do not use AuthKit API behavior as evidence for standalone SSO compatibility unless the specific feature is confirmed to be supported by the selected AuthKit testing mode.

## 4. Test Levels

| Level | Name | Purpose | Provider dependency |
|---|---|---|---|
| U | Unit | Test pure validators, transaction logic, policy adapters, and error mapping. | Stub/fake |
| I | Integration | Test the real application/router/session/store/adapter boundaries in an isolated environment. | Deterministic fake provider adapter; no live external dependency unless explicitly stated |
| E2E | Staging End-to-End | Verify browser redirect, real WorkOS Test Organization, callback, session, protected route, and logout. | Real WorkOS staging/Test Organization |

A mocked provider response is not a real WorkOS E2E result. Test reports must identify the level for each test ID.

## 5. Test Harness Contracts

The implementation may use different concrete technologies, but the test harness must be able to exercise the following boundaries:

| Contract | Minimum observable behavior |
|---|---|
| WorkOS SSO Adapter | Build authorization URL; exchange authorization code; return typed profile; surface provider/network errors. |
| Login Transaction Store | Create transaction; bind it to a browser session; expire it; atomically consume it at most once. |
| Session Manager / Store | Read request-scoped session; regenerate ID; create/destroy session; clear cookie; surface store failures. |
| Organization Mapping | Resolve a trusted WorkOS organization to an allowed local tenant; reject unknown/mismatched mapping. |
| Local Identity Repository | Resolve identity using stable external identity and trusted organization context; reject ambiguity/conflict. |
| Application Authorization | Evaluate actor, tenant, resource, and requested operation independently from SSO authentication. |
| Tool Governance Gateway | Record/return ALLOW, DENY, MODIFY, or ESCALATE for server-side WorkOS operations; never execute on DENY. |
| Audit Sink | Capture decision/result metadata with sensitive values redacted. |

The test harness must support a controllable clock, deterministic provider responses, injected failures, and concurrent requests.

## 6. Synthetic Test Data

Use synthetic values only. These values are placeholders for isolated test fixtures and are not live WorkOS credentials or organization IDs.

| Fixture | Purpose |
|---|---|
| `tenant-alpha` / `org-fixture-alpha` | Expected tenant and organization for a valid login. |
| `tenant-beta` / `org-fixture-beta` | Second tenant for isolation and cross-tenant tests. |
| `user-alpha` / `profile-alpha` | Synthetic external/local identity pair. |
| `user-beta` / `profile-beta` | Second synthetic identity. |
| `provider-saml` | Example allowlisted SSO mode, if configured by the implementation. |
| `provider-unknown` | Provider value that must be rejected. |
| `session-A`, `session-B` | Separate browser-session contexts; never use literal production session identifiers. |
| `resource-alpha-read` | Resource operation permitted to one fixture identity. |
| `resource-alpha-admin` | Resource operation denied to a non-admin fixture identity. |

Secrets, authorization codes, raw state values, and real user data must not be committed to the repository or included in reports.

## 7. Login Transaction Test Contract

The state/transaction implementation must expose behavior equivalent to:

- Create a new high-entropy state for each login attempt.
- Bind the transaction to the initiating browser session.
- Store minimum metadata: transaction ID, state verifier/digest, session binding, expected organization, selected provider/mode, issue time, expiry time, and consumed status.
- Use a finite configurable TTL and an injectable clock.
- Atomically validate and consume a transaction once.
- Reject expired, unknown, mismatched, cross-session, and previously consumed transactions.
- Avoid logging raw state, authorization codes, tokens, or session secrets.

The persistence technology is implementation-specific. The required behavior is not: an in-memory test fake is acceptable for unit tests, but integration tests must exercise the selected shared/transactional store behavior.

## 8. Test Case Template

Each test case must record:

1. Requirement mapping.
2. Test level.
3. Preconditions and controlled fixture.
4. Execution steps.
5. Expected assertions.
6. Evidence output.
7. Result: PASS, FAIL, SKIPPED, or NOT RUN.

A test is PASS only when every mandatory assertion succeeds. A test that was authored but not executed is NOT RUN, not PASS.

## 9. Detailed Runtime Test Cases

### SSO-001 — Valid Authorization Request

- **Requirement mapping:** AUTH-03, AUTH-07.
- **Level:** U + I; E2E smoke coverage.
- **Preconditions:** Valid unauthenticated browser session; trusted tenant/organization configuration; selected login mode is allowlisted; WorkOS adapter is configured with test credentials in the isolated environment.
- **Execution:** Initiate login; capture redirect response and adapter invocation; inspect the transaction store through a test-only interface.
- **Assertions:**
  - Authorization URL is generated by the pinned SDK adapter.
  - Client ID, redirect URI, and organization/provider inputs come from trusted configuration.
  - A new unpredictable state is created and bound to the initiating browser session.
  - A second login attempt produces a distinct state and transaction.
  - No raw state, secret, or authorization code is written to logs.
- **Evidence:** Sanitized redirect metadata, transaction-store assertions, runtime/SDK version record, test result.

### SSO-002 — Invalid Login Provider

- **Requirement mapping:** AUTH-09.
- **Level:** U + I.
- **Preconditions:** Provider allowlist configured; request submits `provider-unknown`.
- **Execution:** Submit login request with unsupported provider value.
- **Assertions:**
  - Request is rejected with a controlled client-safe error.
  - WorkOS authorization URL generation is not invoked.
  - No valid login transaction is created.
  - No redirect to an external authorization endpoint occurs.
- **Evidence:** HTTP response assertion, adapter call count, transaction-store state, test result.

### SSO-003 — Missing Callback Code

- **Requirement mapping:** AUTH-04, AUTH-10.
- **Level:** I.
- **Preconditions:** Valid, unexpired state transaction bound to the callback browser session; callback contains neither a valid authorization code nor a provider error.
- **Execution:** Send callback with valid state and missing/empty code.
- **Assertions:**
  - State is validated and atomically consumed.
  - Callback fails closed.
  - Code exchange is not invoked.
  - No local identity or authenticated session is created.
  - Error response contains no sensitive diagnostic data.
- **Evidence:** Callback response, transaction consumption result, adapter call count, session-store assertion.

### SSO-004 — WorkOS Provider Error

- **Requirement mapping:** AUTH-04, AUTH-10.
- **Level:** I.
- **Preconditions:** Valid state transaction; callback contains a provider error and the corresponding state.
- **Execution:** Send provider-error callback.
- **Assertions:**
  - State is validated and atomically consumed before the provider error is processed.
  - Code exchange is not invoked.
  - No local identity or authenticated session is created.
  - User receives a safe error outcome.
  - Replaying the same error callback is rejected.
- **Evidence:** Sanitized callback response, state consumption assertion, adapter call count, session assertion.

### SSO-005 — Missing, Tampered, Mismatched, or Expired State

- **Requirement mapping:** AUTH-03, AUTH-04.
- **Level:** U + I.
- **Preconditions:** Test transactions exist for valid, expired, and session-bound cases; controlled clock is available.
- **Execution:** Run parameterized subcases: missing state; random/tampered state; valid state from another transaction; expired state; state bound to another browser session.
- **Assertions:**
  - Every invalid subcase is rejected.
  - Code exchange is never invoked.
  - No local identity or authenticated session is created.
  - Failure reason is classified without logging the raw state.
- **Evidence:** Parameterized test results, adapter call count, transaction-store assertions, redacted logs.

### SSO-006 — WorkOS Organization Mismatch

- **Requirement mapping:** AUTH-05.
- **Level:** I; E2E negative case where staging configuration permits.
- **Preconditions:** Login transaction expects `org-fixture-alpha`; fake WorkOS exchange returns a valid-shaped profile for `org-fixture-beta`.
- **Execution:** Complete state validation and code exchange; submit the mismatched profile response.
- **Assertions:**
  - Returned organization is compared with trusted transaction/configuration context.
  - Mismatch is rejected before local identity resolution and session creation.
  - No tenant membership or access grant is created.
  - A redacted audit denial event is recorded.
- **Evidence:** Profile-validation result with synthetic identifiers, identity-repository call count, session assertion, audit event.

### SSO-007 — Two Users Log In Concurrently

- **Requirement mapping:** AUTH-01, AUTH-02.
- **Level:** I.
- **Preconditions:** Two independent browser sessions and synthetic identities; concurrent request runner.
- **Execution:** Start and complete two login flows in parallel with separate cookies, state transactions, profiles, and sessions.
- **Assertions:**
  - Each request uses its own `req.session`.
  - State and profile for user-alpha never appear in user-beta's session and vice versa.
  - Session IDs are distinct.
  - No module-level shared login/profile property is observed.
  - Both flows complete or fail independently.
- **Evidence:** Parallel run report, sanitized session correlation IDs, no-cross-leak assertions.

### SSO-008 — Unauthenticated Protected Request

- **Requirement mapping:** Protected-resource authentication/authorization boundary.
- **Level:** I.
- **Preconditions:** Protected route configured; request has no valid application session.
- **Execution:** Request the protected resource without a session cookie and with an unknown/expired session cookie.
- **Assertions:**
  - Access is denied or redirected to the approved login entry point.
  - Protected resource handler is not executed.
  - No implicit identity is inferred from query parameters, headers, or email.
- **Evidence:** HTTP response, route invocation counter, authorization decision record.

### SSO-009 — Authenticated User Lacks Required Permission

- **Requirement mapping:** INV-001, INV-002; application authorization.
- **Level:** I.
- **Preconditions:** Valid authenticated session for a non-admin synthetic user; resource requires an admin permission.
- **Execution:** Request the protected admin operation.
- **Assertions:**
  - Authentication remains valid.
  - Application Authorization denies the requested operation.
  - Protected mutation/handler is not executed.
  - Denial is attributable to the local policy decision, not misreported as WorkOS authentication failure.
- **Evidence:** Sanitized authorization decision, HTTP response, handler call count.

### SSO-010 — Logout

- **Requirement mapping:** AUTH-06.
- **Level:** I; E2E smoke coverage.
- **Preconditions:** Valid authenticated application session.
- **Execution:** Invoke the supported logout endpoint using the required method and CSRF protection; then replay the old cookie against a protected route.
- **Assertions:**
  - Server-side session is destroyed.
  - Cookie is expired/cleared with matching path/domain attributes.
  - Old session cannot access protected resources.
  - Logout is safe when repeated.
- **Evidence:** Session-store before/after state, Set-Cookie header attributes, protected-route denial.

### SSO-011 — WorkOS API Timeout

- **Requirement mapping:** AUTH-07, AUTH-10.
- **Level:** U + I.
- **Preconditions:** WorkOS adapter can simulate timeout, network failure, and retryable/non-retryable error classes.
- **Execution:** Trigger timeout during authorization-code exchange.
- **Assertions:**
  - Application returns a controlled failure within configured timeout bounds.
  - No local identity or authenticated session is created.
  - Consumed login transaction is not reused for an automatic second exchange.
  - No secret or raw code appears in logs.
  - Retry behavior, where configured, does not create duplicate sessions or replay a consumed transaction.
- **Evidence:** Failure classification, timing metadata, adapter invocation count, session assertion, redacted logs.

### SSO-012 — Expired or Replayed Authorization Code

- **Requirement mapping:** AUTH-07, AUTH-10.
- **Level:** U + I; staging negative coverage only when supported by the WorkOS test setup.
- **Preconditions:** Provider fake can reject an expired code and a previously exchanged code; staging test organization is isolated for any live attempt.
- **Execution:** Exercise expired-code exchange and attempt a second exchange with a code already successfully exchanged.
- **Assertions:**
  - Adapter maps provider rejection to a controlled authentication failure.
  - Replay does not create a second authenticated session.
  - No local identity/session is created on the rejected attempt.
  - Raw code is not logged.
- **Evidence:** Adapter error mapping, code-exchange call history with values redacted, session assertions.

### SSO-013 — Session Fixation Attempt

- **Requirement mapping:** AUTH-06.
- **Level:** I.
- **Preconditions:** Browser has a known pre-authentication session cookie in the test harness; successful synthetic login available.
- **Execution:** Capture pre-auth session ID; complete valid SSO callback; capture post-auth session ID.
- **Assertions:**
  - Session ID changes after authentication.
  - The pre-authentication ID cannot be used as an authenticated session.
  - Only explicitly permitted pre-authentication data is retained.
  - Session rotation occurs before protected access is enabled.
- **Evidence:** Sanitized before/after session identifiers or hashes, old-session denial assertion.

### SSO-014 — OAuth State Replay and Concurrent Consumption

- **Requirement mapping:** AUTH-03, AUTH-04.
- **Level:** U + I.
- **Preconditions:** One valid, unconsumed state transaction; atomic consume operation available.
- **Execution:** Submit the same valid callback twice sequentially and then submit two callbacks concurrently using the same transaction.
- **Assertions:**
  - Exactly one consume operation succeeds.
  - At most one code exchange is invoked.
  - All later/concurrent duplicate callbacks are rejected.
  - No duplicate authenticated session or identity provisioning occurs.
- **Evidence:** Atomic-store result, callback outcomes, adapter call count, session creation count.

### SSO-015 — Cross-tenant Identity Mapping Conflict

- **Requirement mapping:** AUTH-05.
- **Level:** U + I.
- **Preconditions:** Valid profile maps to organization alpha, but local identity repository contains a conflicting or ambiguous association with tenant beta.
- **Execution:** Complete a profile validation for tenant alpha and attempt local identity resolution.
- **Assertions:**
  - Local identity mapping uses a stable external subject/profile identifier together with trusted provider/organization context.
  - Email address or email domain alone is not used to merge accounts or change tenant membership.
  - Conflicting/ambiguous mapping is denied or sent to a separately controlled provisioning/review workflow.
  - No session or tenant access is created from ambiguous mapping.
- **Evidence:** Synthetic mapping fixture, resolver result, audit denial event, session assertion.

### SSO-016 — Missing or Orphan Pre-authentication Session

- **Requirement mapping:** AUTH-01, AUTH-04, AUTH-06.
- **Level:** I.
- **Preconditions:** Valid state was created in one browser session; callback is sent without the original cookie, with an expired cookie, or with a cookie for a different session.
- **Execution:** Submit each callback variation.
- **Assertions:**
  - Session binding fails closed.
  - Callback state is not accepted from another browser session.
  - Code exchange is not invoked.
  - No authenticated session is created.
- **Evidence:** Cookie/session binding assertions, adapter call count, HTTP result.

### SSO-017 — Session Store Unavailable

- **Requirement mapping:** AUTH-08.
- **Level:** I.
- **Preconditions:** Session store can be made unavailable or configured to fail reads/writes.
- **Execution:** Exercise login initialization, post-callback session creation, and protected-session lookup during store failure.
- **Assertions:**
  - Application does not fall back silently to process-local shared state.
  - No authentication success is reported when session creation cannot be persisted.
  - Protected resource access is denied when session state cannot be verified.
  - Failure is observable through safe operational telemetry.
- **Evidence:** Injected failure record, response assertions, store call history, no-session assertion.

### SSO-018 — Concurrent Sessions Across Multiple Application Instances

- **Requirement mapping:** AUTH-01, AUTH-02, AUTH-08.
- **Level:** I.
- **Preconditions:** Two application instances share the selected session and transaction store; load balancer or test harness can route requests to different instances.
- **Execution:** Initiate login on instance A; process callback on instance B with the same legitimate browser cookie; concurrently run another user's flow.
- **Assertions:**
  - Legitimate transaction/session correlation works across instances.
  - Session and identity data do not leak between users.
  - Atomic state consumption is shared across instances.
  - Duplicate callback cannot succeed on a second instance.
  - Store outage on one instance does not result in an unsafe local fallback.
- **Evidence:** Instance IDs, sanitized transaction IDs, shared-store observations, concurrency results.

### SSO-019 — Invalid or Malformed WorkOS Profile

- **Requirement mapping:** AUTH-05, AUTH-10.
- **Level:** U + I.
- **Preconditions:** Adapter can return malformed profile variants: missing stable profile identifier; missing organization ID; invalid data types; incomplete required attributes; unexpected response shape.
- **Execution:** Run callback exchange with each malformed profile.
- **Assertions:**
  - Profile validation rejects each invalid shape.
  - Organization validation and local identity resolution do not proceed when required fields are absent.
  - No application session is created.
  - Safe error and redacted audit outcome are produced.
- **Evidence:** Parameterized validation results, identity/session call counts, redacted logs.

### SSO-020 — Authenticated User Accesses Unauthorized Business Resource

- **Requirement mapping:** INV-001, INV-002; protected-resource authorization.
- **Level:** I.
- **Preconditions:** User has a valid authenticated session but lacks permission for a specific tenant/resource/operation.
- **Execution:** Request an operation outside the user's granted permission set; repeat with an allowed operation as a control.
- **Assertions:**
  - Authentication remains valid in both requests.
  - Unauthorized operation is denied and its business handler is not invoked.
  - Allowed control operation follows the policy decision and is not blocked solely because the user is authenticated via SSO.
  - Decision is tenant/resource/operation-specific.
- **Evidence:** Paired allow/deny decision records, handler invocation counts, HTTP responses.

## 10. Supplemental Compatibility and Security Checks

These checks supplement SSO-001 through SSO-020 and are required before Gate B/C acceptance.

| Check ID | Scenario | Expected result |
|---|---|---|
| COMPAT-001 | CI Node.js runtime versus selected SDK supported runtime | Runtime version is pinned and verified against the exact SDK version's documented support range. |
| COMPAT-002 | WorkOS SDK API surface | Authorization URL/code-exchange methods and parameter/response types compile and run against the locked SDK version. |
| COMPAT-003 | Dependency reproducibility | Clean install from lockfile produces the same selected SDK/runtime dependency graph. |
| SEC-LOG-001 | Sensitive log redaction | No raw authorization code, access token, client secret, session secret, or raw state appears in captured logs/reports. |
| SEC-CONFIG-001 | Trusted configuration | Redirect URI, client ID, provider allowlist, and organization/tenant mapping are not taken from untrusted request parameters. |

## 11. Test Evidence Contract

Every test run must record:

| Field | Requirement |
|---|---|
| `test_run_id` | Unique test execution identifier. |
| `repository` | Full repository name. |
| `branch` | Branch used for the test run. |
| `commit_sha` | Exact tested commit. |
| `test_spec_version` | TST-SSO-001 version. |
| `test_id` | SSO/COMPAT/SEC test identifier. |
| `test_level` | U, I, or E2E. |
| `runtime_version` | Exact Node.js/runtime version. |
| `sdk_version` | Exact installed WorkOS SDK version. |
| `result` | PASS, FAIL, SKIPPED, or NOT RUN. |
| `started_at` / `completed_at` | Test execution timestamps. |
| `evidence_uri` | Repository/CI artifact reference. |
| `trace_id` | Correlation identifier when available. |
| `failure_reason` | Sanitized failure detail or null. |

JUnit XML must preserve test IDs in the test case name or classname. Reports must distinguish skipped tests from passed tests. Never place secrets or raw OAuth values in JUnit properties, attachments, console logs, or artifact names.

## 12. Execution Order and Exit Criteria

1. Implement and unit-test state generation, validation, and atomic consumption.
2. Implement the callback and organization-validation unit tests.
3. Implement the Express/session integration tests.
4. Implement local identity and authorization integration tests.
5. Implement shared-store and multi-instance tests.
6. Verify SDK/runtime compatibility from the pinned dependency lockfile.
7. Run staging E2E tests against a real WorkOS Test Organization.
8. Publish JUnit and supporting sanitized evidence.
9. Review failures, skipped tests, and requirement traceability.

**Test design exit criteria:** All 20 SSO tests have setup, actions, assertions, level, and evidence definitions.

**Runtime verification exit criteria:** Every required test is executed against a named implementation commit; no mandatory security test remains FAIL or unexplained SKIPPED.

## 13. Current Execution Status

- **Test design:** COMPLETE.
- **Executable test code:** NOT CREATED.
- **Runtime implementation:** NOT PRESENT / NOT VERIFIED.
- **SSO test execution:** NOT RUN.
- **JUnit evidence:** NOT GENERATED.
- **Staging WorkOS E2E:** NOT RUN.
- **Acceptance:** NOT ACCEPTED.

A complete test design is not evidence that the runtime tests have been implemented or executed.
