# WorkOS SSO Architecture & Runtime Acceptance Specification

- **Document ID:** ARD-SSO-001
- **Version:** 1.0.1
- **Status:** SPECIFICATION REVIEWED (CORRECTIONS APPLIED)
- **System Domain:** Identity & Authentication Integration
- **External Provider:** WorkOS SSO
- **Repository Change Scope:** Specification-only
- **Acceptance Status:** GATE A REVIEW IN PROGRESS
- **Last Updated:** 2026-12-11

## 1. Purpose

This document defines the architecture boundaries, security requirements, runtime test matrix, CI evidence requirements, and independent acceptance criteria for a WorkOS Single Sign-On (SSO) integration.

WorkOS is an external authentication service. The WorkOS Node.js SDK is an integration adapter; it is not the application's identity policy engine, authorization engine, session manager, or governance layer.

This document is an implementation baseline. It does not claim that the archived WorkOS example application is production-ready, and it does not authorize changes to application runtime code.

## 2. Scope

### 2.1 In Scope

- WorkOS SSO authorization initiation and browser redirect.
- Per-login OAuth state generation, transaction correlation, expiration, and single-use validation.
- WorkOS authorization-code exchange.
- Organization identity validation against trusted server-side configuration.
- Local identity resolution and tenant association.
- Application session creation, isolation, rotation, expiration, and logout.
- Application-level resource and operation authorization.
- Pre-execution governance and post-execution response validation for server-side external operations.
- Unit tests, integration tests, and staging end-to-end tests.
- CI evidence and independent acceptance.

### 2.2 Out of Scope

- WorkOS or Identity Provider internal implementation.
- Identity Provider administration and federation onboarding.
- Product-specific business authorization rules beyond defining the enforcement boundary.
- Production deployment approval.
- Automatic migration between standalone WorkOS SSO and AuthKit.

Standalone WorkOS SSO and AuthKit are distinct integration approaches. Their authorization initiation and callback/code-exchange paths must not be mixed. Any migration must follow the relevant WorkOS migration guidance and be verified as a separate change.

## 3. Architecture Principles and Invariants

The following invariants are mandatory for design, implementation, and verification.

| ID | Invariant |
|---|---|
| INV-001 | Authentication is not Authorization. |
| INV-002 | WorkOS authentication success does not imply application resource access. |
| INV-003 | IPL is a system-wide intelligence and governance substrate; it is not an Agent or an Orchestrator node. |
| INV-004 | The WorkOS SDK Adapter performs integration; it does not make independent governance decisions. |
| INV-005 | The Database is a persistence substrate, not Memory, Knowledge, Evidence, or State itself. |
| INV-006 | Application Session State is distinct from Conversation History, Memory, and Identity Knowledge. |
| INV-007 | Unknown or unverifiable identity, tenant, or authorization context is not permission. |
| INV-008 | Missing, invalid, expired, mismatched, or replayed OAuth state must be rejected. |
| INV-009 | Organization mismatch must be rejected before local identity resolution or session creation. |
| INV-010 | Every governed server-side external operation passes pre-execution governance. |
| INV-011 | Every external operation result is validated after execution and before being trusted. |
| INV-012 | Specification PASS does not imply Runtime Enforcement PASS or Independent ACCEPTANCE. |

**Fail-closed rule:** If identity, state correlation, organization mapping, session integrity, or authorization cannot be verified, protected access must not be granted.

## 4. Architecture

### 4.1 Component Responsibilities

| Component | Responsibility |
|---|---|
| Application | Receives login requests, handles callbacks, and serves protected resources. |
| Identity Context | Carries request authentication status and the initiating browser/session context before authentication; carries a resolved actor and trusted tenant context only after identity validation. |
| IPL | Evaluates identity policy, risk, governance constraints, and application authorization boundaries. |
| Stateful Orchestrator | Coordinates login transactions, state correlation, callback processing, and workflow state transitions. |
| Tool Governance Gateway | Performs pre-execution authorization for server-side external operations and validates returned results. |
| WorkOS SDK Adapter | Encapsulates the selected, version-pinned WorkOS SDK API. |
| WorkOS SSO | External authentication service that coordinates the configured SSO connection. |
| Identity Provider | Performs the configured SAML or OIDC identity authentication. |
| Callback Validator | Validates callback parameters and the returned WorkOS profile. |
| Local Identity Resolver | Maps a validated external identity and organization to a local application identity. |
| Session Manager | Creates and manages request-scoped application authentication sessions. |
| Application Authorization | Enforces tenant, resource, and operation permissions on protected application requests. |
| Persistence Layer | Stores identity mappings, session metadata where appropriate, transaction metadata, and audit records. |

### 4.2 Path A — Browser Authentication and Redirect

The browser redirect is a user-agent navigation flow. It does not need to be proxied through the Tool Governance Gateway.

```text
APPLICATION LOGIN REQUEST
          |
          v
APPLICATION LOGIN ROUTE
          |
          v
IDENTITY / REQUEST CONTEXT
          |
          v
IPL POLICY DECISION
          |
          v
STATEFUL ORCHESTRATOR
          |
          v
CREATE LOGIN TRANSACTION
  - random state
  - session correlation
  - expiration
  - trusted organization/provider context
          |
          v
WORKOS AUTHORIZATION URL
          |
          v
HTTP REDIRECT TO WORKOS
          |
          v
WORKOS SSO / IDENTITY PROVIDER
          |
          v
APPLICATION CALLBACK
```

### 4.3 Path B — Governed Server-side Integration and Callback

```text
APPLICATION CALLBACK
          |
          v
STATEFUL ORCHESTRATOR
          |
          v
CALLBACK PARAMETER VALIDATION
  - state present
  - state matches this browser session
  - state not expired
  - state not previously consumed
          |
          v
ATOMIC STATE CONSUMPTION
          |
          v
      CALLBACK RESULT
        /       \\
       v         v
PROVIDER ERROR  SUCCESS
       |         |
       v         v
SAFE ERROR /   REQUIRE CODE
AUDIT; STOP       |
                 v
        IPL GOVERNANCE DECISION
                 |
                 v
        TOOL GOVERNANCE GATEWAY
  - actor and tenant context
  - operation and scope validation
  - input validation
  - risk / impact / reversibility
  - ALLOW / DENY / MODIFY / ESCALATE
          |
          v
WORKOS SDK ADAPTER
          |
          v
AUTHORIZATION-CODE EXCHANGE
          |
          v
POST-EXECUTION RESPONSE VALIDATION
  - WorkOS response shape
  - profile integrity
  - organization ID
          |
          v
LOCAL IDENTITY RESOLUTION
          |
          v
SESSION ID REGENERATION / SESSION CREATION
          |
          v
AUDIT / PERSISTENCE

PROTECTED RESOURCE REQUEST (SEPARATE REQUEST)
          |
          v
IPL / APPLICATION AUTHORIZATION
          |
          v
ALLOW OR DENY RESOURCE OPERATION
```

The callback state must be validated and atomically consumed for both successful and provider-error callback outcomes before the application processes the outcome. A callback with missing or invalid state is rejected even when it also contains a provider error. The returned profile and its organization must be validated after code exchange and before local identity mapping or session creation.

Before authentication, the Gateway receives an unauthenticated request context plus the trusted login-transaction context; it must not infer a verified actor from an untrusted callback parameter. After identity resolution, subsequent protected-resource requests carry the resolved local actor and tenant context.

The Gateway governs server-side external operations. It does not need to intercept the browser's HTTP redirect to WorkOS. Application resource authorization is evaluated on the protected-resource request after session establishment, not represented as an unconditional grant during the SSO callback.

### 4.4 Authentication and Authorization Separation

**Authentication** establishes which external identity completed the configured sign-in flow.

**Application authorization** determines whether the resolved local identity may access a particular tenant, resource, or operation.

A successful WorkOS authentication response is not an application permission grant. Protected routes must make an authorization decision using trusted local identity and application policy on each relevant request.

## 5. Security Requirements

### AUTH-01 — Session Middleware Placement

The Express session middleware must be mounted on the main Express application, before the application mounts the SSO router.

**Acceptance criteria**

- The actual main application request chain includes the session middleware.
- The SSO router does not create a separate Express application whose middleware is disconnected from the main application.
- Integration tests demonstrate that callback and protected routes receive the expected request-scoped session.

### AUTH-02 — Request-scoped Session Isolation

Per-user session data must be accessed through `req.session`. The imported `express-session` middleware function must not be used as a shared user-session object.

**Acceptance criteria**

- No module-level shared login flag, profile, or session data is used.
- Concurrent users cannot read or overwrite each other's authentication state or profile.
- Cross-user session isolation tests pass.

### AUTH-03 — Secure OAuth State Generation

Generate a cryptographically secure, unpredictable state value for every login transaction.

**Acceptance criteria**

- Use a cryptographically secure random generator.
- Bind the transaction to the initiating browser session.
- Store only the minimum transaction metadata needed for validation.
- Apply a finite expiration time.
- Do not log raw state values.
- Do not reuse state values across login transactions.

### AUTH-04 — OAuth State Validation and Single-use Consumption

Validate the callback state against the transaction created for the initiating browser session.

**Acceptance criteria**

- Missing state: reject.
- Mismatched state: reject.
- Expired state: reject.
- State associated with another browser session: reject.
- Previously consumed state: reject.
- State consumption is atomic so concurrent/replayed callbacks cannot both succeed.
- Consume the transaction before exchanging the authorization code; when exchange fails, require a new login transaction rather than reusing the consumed state.
- Validate and atomically consume state on every callback path. Missing state on a provider-error callback is rejected; do not bypass correlation because the provider returned an error.

### AUTH-05 — Organization Identity Validation

Validate the WorkOS profile's `organizationId` against a trusted server-side organization/tenant mapping.

**Acceptance criteria**

- The expected organization is derived from trusted server-side login transaction/configuration, not from an untrusted callback or browser parameter.
- An organization mismatch is rejected before local identity resolution and session creation.
- An unknown organization mapping is rejected or sent to an explicitly controlled provisioning workflow.
- Local identity mapping uses a stable provider-issued subject/profile identifier scoped by provider and validated organization; email address/domain alone is not used as the identity key.
- Email domain alone is not treated as sufficient evidence for identity linking or tenant assignment.

### AUTH-06 — Secure Session Lifecycle

Establish a fresh application session only after callback, profile, organization, and local identity validation succeed.

**Acceptance criteria**

- Regenerate the session identifier after successful authentication to mitigate session fixation.
- Preserve only explicitly approved pre-authentication data when creating the authenticated session.
- Use `HttpOnly` cookies and `Secure` cookies in HTTPS production deployments.
- Define a deliberate `SameSite` policy compatible with the selected callback flow.
- Configure session expiration and idle timeout.
- Do not use the Express default MemoryStore as the production session store.
- Logout destroys the server-side session and expires/clears the corresponding cookie.
- Logout and other state-changing endpoints apply appropriate CSRF protection.

### AUTH-07 — SDK and Runtime Compatibility

Verify the WorkOS SDK API against the exact dependency version selected by the implementation.

**Acceptance criteria**

- Pin the Node.js runtime version used by CI and deployment.
- Pin the WorkOS SDK through the package manifest and lockfile.
- Verify method names, parameter casing, callback behavior, and response types against that installed SDK version.
- Treat documentation/version differences as compatibility questions to test, not as proven incompatibilities.
- Do not treat an old example README runtime claim as a current SDK requirement.
- Re-run relevant regression tests after SDK or runtime upgrades.

### AUTH-08 — Session Persistence and Failure Handling

Use a suitable shared session store for multi-instance production deployments.

**Acceptance criteria**

- Production does not rely on process-local in-memory session storage.
- Session-store unavailability fails closed for authentication and protected access.
- Session store access follows least privilege.
- Session expiration, revocation, and operational failure behavior are defined and tested.

### AUTH-09 — Login Provider Input Validation

Validate login method/provider input against a server-side allowlist.

**Acceptance criteria**

- Only configured provider identifiers and supported login modes are accepted.
- Arbitrary request-body values are not passed directly into WorkOS authorization parameters.
- Invalid values are rejected before generating an authorization URL.

### AUTH-10 — Callback and Error Handling

Validate callback parameters and handle provider and network failures without exposing sensitive internals.

**Acceptance criteria**

- Missing or malformed authorization code is rejected.
- Provider error callbacks are handled safely and do not create a session.
- WorkOS API timeouts and unexpected responses produce controlled failures.
- Authorization codes, access tokens, client secrets, session secrets, and raw state values are never written to general logs or user-facing errors.
- Error responses do not expose stack traces or sensitive identity details.

## 6. Runtime Verification Test Matrix

The following test cases define the minimum runtime verification baseline.

| Test ID | Scenario | Expected result |
|---|---|---|
| SSO-001 | Valid authorization request | Authorization URL generated with expected server-side parameters. |
| SSO-002 | Invalid login provider | Request rejected before WorkOS redirect. |
| SSO-003 | Missing callback code | Callback rejected; no session created. |
| SSO-004 | WorkOS returns provider error | Safe error handling; no authenticated session. |
| SSO-005 | Missing or tampered state | Callback rejected. |
| SSO-006 | Organization mismatch | Authentication rejected before local identity/session creation. |
| SSO-007 | Two users log in concurrently | Request-scoped session isolation preserved. |
| SSO-008 | Unauthenticated protected request | Access denied. |
| SSO-009 | Authenticated user lacks required permission | Authorization denied. |
| SSO-010 | Logout | Server-side application session destroyed and cookie expired. |
| SSO-011 | WorkOS API timeout | Controlled failure; no authenticated session. |
| SSO-012 | Expired or replayed authorization code | Code exchange rejected; no authenticated session. |
| SSO-013 | Session fixation attempt | Session identifier regenerated after authentication. |
| SSO-014 | Previously consumed OAuth state replay | Callback rejected; only one transaction consumption succeeds. |
| SSO-015 | Cross-tenant identity mapping | Local identity resolution rejected. |
| SSO-016 | Missing/orphan pre-authentication session cookie | Callback rejected. |
| SSO-017 | Session store unavailable | Authentication/protected access fails closed. |
| SSO-018 | Concurrent sessions across application instances | Session isolation and transaction correlation preserved. |
| SSO-019 | Invalid or malformed WorkOS profile | Response rejected before local identity/session creation. |
| SSO-020 | Unauthorized business resource access | Authentication may remain valid, but resource authorization is denied. |

### 6.1 Unit Tests

At minimum, unit-test the following independently:

- State generator and state digest/correlation logic.
- State expiration and atomic single-use consumption.
- Organization validator.
- Provider allowlist validator.
- Callback parameter validator.
- WorkOS SDK adapter and error mapping.
- Local identity resolver.
- Session lifecycle manager.
- Application authorization policy.

### 6.2 Integration Tests

Verify the real component boundaries:

- Main Express application ↔ session middleware ↔ SSO router.
- Application ↔ Stateful Orchestrator.
- Orchestrator ↔ IPL decision interface.
- Orchestrator ↔ Tool Governance Gateway.
- Gateway ↔ WorkOS SDK Adapter.
- Callback Validator ↔ Local Identity Resolver.
- Identity Resolver ↔ Persistence Layer.
- Session Manager ↔ shared session store.
- Protected route ↔ Application Authorization.

Use deterministic fakes/mocks for provider error conditions and isolated local integration tests. Do not represent mocked provider tests as real WorkOS E2E evidence.

### 6.3 Staging End-to-End Tests

Use a real WorkOS Test Organization and a separately configured staging application to verify:

- Authorization URL and browser redirect.
- Identity Provider authentication.
- Callback processing and state correlation.
- Organization validation.
- Local identity resolution.
- Application session creation and protected-route access.
- Logout and session invalidation.

WorkOS AuthKit Emulator capabilities must not be assumed to cover all standalone SSO API operations. Verify the current feature compatibility for each test before using the emulator as evidence. Retain real staging tests for integration boundaries not covered by the emulator.

### 6.4 Requirement-to-Test Traceability

The companion Runtime Test Specification provides execution details. The minimum traceability mapping is:

| Requirement | Primary test coverage |
|---|---|
| AUTH-01 — Session middleware placement | SSO-007, SSO-016, SSO-018 |
| AUTH-02 — Request-scoped session isolation | SSO-007, SSO-018 |
| AUTH-03 — Secure state generation | SSO-001, SSO-005, SSO-014 |
| AUTH-04 — State validation and single-use consumption | SSO-005, SSO-014, SSO-016 |
| AUTH-05 — Organization validation | SSO-006, SSO-015, SSO-019 |
| AUTH-06 — Session lifecycle | SSO-010, SSO-013, SSO-016 |
| AUTH-07 — SDK/runtime compatibility | SSO-001, SSO-011, SSO-012; COMPAT-001, COMPAT-002, COMPAT-003; plus CI dependency/runtime evidence |
| AUTH-08 — Session persistence/failure handling | SSO-017, SSO-018 |
| AUTH-09 — Provider allowlist | SSO-002 |
| AUTH-10 — Callback/error handling | SSO-003, SSO-004, SSO-011, SSO-019 |
| Protected-resource authentication/authorization boundary | SSO-008, SSO-009, SSO-020 |

A single test may support multiple requirements, but each requirement must have at least one positive or negative assertion appropriate to its security objective. The companion test specification defines the setup, execution, assertion, test level, and required evidence for each test ID.

## 7. Failure and Security Handling

The following failures must never result in an authenticated application session or a protected-resource permission grant:

| Failure condition | Required action |
|---|---|
| Missing, mismatched, expired, or replayed state | DENY |
| State/session correlation failure | DENY |
| Organization mismatch or unknown mapping | DENY |
| Invalid provider input | DENY |
| Missing authorization code | DENY |
| Invalid or malformed WorkOS profile | DENY |
| Local identity mapping ambiguity | DENY or controlled review workflow |
| Session-store failure | DENY |
| Authorization policy unavailable | DENY |
| WorkOS timeout or provider error | Controlled failure; no session |
| Insufficient resource permission | DENY |

User-facing errors must be safe and generic. Sensitive diagnostic detail belongs only in access-controlled audit/diagnostic channels with appropriate redaction.

## 8. Audit and Persistence Requirements

Audit records should include, where applicable:

- `event_id`
- `tenant_id`
- `actor_id` (only after trusted resolution)
- `provider`
- `organization_id`
- `authentication_flow_id`
- `trace_id`
- `event_type`
- `decision`
- `reason_code`
- `created_at`
- `verification_status`

Never persist authorization codes, access tokens, client secrets, session secrets, or raw OAuth state in general audit records. Apply retention, access-control, and tenant-isolation policies to all persisted identity and audit metadata.

The database stores identity mappings, session metadata, transaction metadata, audit records, and verification records. It remains the persistence substrate; it is not itself Memory, Knowledge, Evidence, or runtime State.

## 9. CI Verification Evidence

CI must produce reviewable evidence tied to the tested commit, branch, runtime, and dependency set.

### 9.1 Required Evidence

1. Node.js runtime version report.
2. WorkOS SDK version and lockfile evidence.
3. Unit test results.
4. Integration test results.
5. Staging E2E results or an explicit, justified statement that staging credentials/environment are unavailable.
6. JUnit XML reports.
7. Security negative-test results.
8. Requirement-to-test traceability.
9. CI execution metadata, including repository, branch, commit SHA, and workflow run.
10. Failure reports and skipped-test reasons.

### 9.2 CI Gates

| Gate | Verification scope | PASS criteria |
|---|---|---|
| Gate A — Specification | Architecture, security requirements, and traceability | Requirements are complete, unambiguous, and mapped to tests. |
| Gate B — Runtime Enforcement | Runtime implementation and security tests | Required positive and negative runtime tests pass. |
| Gate C — Evidence Integrity | CI outputs and test provenance | Evidence is complete, attributable to the tested commit, and reproducible. |

A placeholder test, an empty suite, or a command that exits successfully without executing the required tests is not PASS evidence. A test report must distinguish PASS, FAIL, SKIPPED, and NOT RUN.

## 10. Independent Acceptance

CI success alone does not authorize acceptance.

### 10.1 Acceptance Checklist

- [ ] Architecture Specification reviewed.
- [ ] Security Requirements AUTH-01 through AUTH-10 reviewed and verified.
- [ ] Runtime Test Cases SSO-001 through SSO-020 executed or explicitly dispositioned.
- [ ] Critical negative tests passed.
- [ ] Concurrent-user session isolation demonstrated.
- [ ] OAuth state expiration, single-use, and replay protection demonstrated.
- [ ] Organization validation demonstrated.
- [ ] Authentication and application authorization are independently enforced.
- [ ] Runtime and SDK compatibility verified against the lockfile.
- [ ] CI Evidence complete and attributable to the implementation commit.
- [ ] Requirement-to-test-to-CI evidence traceability reviewed.
- [ ] Independent reviewer decision recorded.

### 10.2 Acceptance States

| Status | Meaning |
|---|---|
| NOT_STARTED | Verification has not started. |
| IN_PROGRESS | Specification, implementation, or verification is in progress. |
| SPECIFICATION_PASS | Architecture and security requirements have passed review. |
| RUNTIME_ENFORCEMENT_PASS | Required runtime controls and tests have passed. |
| CI_EVIDENCE_PASS | Required CI evidence is complete and verifiable. |
| INDEPENDENT_ACCEPTED | An authorized independent reviewer has accepted the evidence. |
| REJECTED | One or more mandatory acceptance criteria failed. |

The following states are independent and must not be collapsed into one CI status:

```text
SPECIFICATION PASS
        !=
RUNTIME ENFORCEMENT PASS
        !=
CI EVIDENCE PASS
        !=
INDEPENDENT ACCEPTANCE
```

## 11. Repository Implementation Strategy

Implementation must proceed on a dedicated feature branch. The default branch must not be modified directly.

```text
MAIN BASELINE
     |
     v
DEDICATED FEATURE BRANCH
     |
     v
ARCHITECTURE / SECURITY SPECIFICATION
     |
     v
RUNTIME TEST SPECIFICATION
     |
     v
RUNTIME IMPLEMENTATION
     |
     v
CI VERIFICATION
     |
     v
EVIDENCE REVIEW
     |
     v
INDEPENDENT ACCEPTANCE
     |
     v
PULL REQUEST REVIEW
```

Repository governance requirements:

- Keep this document-only change separate from runtime implementation.
- Do not modify runtime code, CI workflows, dependency files, or unrelated documentation in the specification-only change.
- Do not write directly to the default branch.
- Preserve existing interfaces and unrelated files.
- Prefer the smallest reliable change.
- Do not claim runtime enforcement or production readiness from specification-only CI evidence.
- Treat the archived WorkOS example repository as reference material only.
- Require CI evidence and independent review before merge acceptance.

## 12. Final Acceptance Decision

This document establishes the WorkOS SSO Architecture and Runtime Acceptance baseline. Its current status is **ARCHITECTURE DRAFT**.

Approval of this document establishes specification readiness only. It does not prove that any runtime control has been implemented, tested, or independently accepted.

Production readiness requires the complete sequence:

```text
ARCHITECTURE DEFINED
        |
        v
SECURITY REQUIREMENTS VERIFIED
        |
        v
RUNTIME ENFORCEMENT TESTED
        |
        v
CI EVIDENCE VERIFIED
        |
        v
INDEPENDENT ACCEPTANCE
        |
        v
PRODUCTION READINESS REVIEW
```

- **Specification status:** REVIEWED WITH CORRECTIONS; Gate A traceability is completed in the companion Runtime Test Specification.
- **Runtime enforcement status:** NOT VERIFIED
- **CI evidence status:** NOT GENERATED
- **Independent acceptance status:** NOT ACCEPTED

**Acceptance authority:** Authorized independent reviewer under the repository's engineering governance process.
