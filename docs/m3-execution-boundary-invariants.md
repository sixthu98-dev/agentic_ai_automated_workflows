# M3 Execution Boundary Invariants and Audit Event Contract

**Status:** Normative security contract / implementation pending  
**Applies to:** PR #17 — M3 production-grade model execution authorization  
**Enforcement owner:** Runtime Owner-controlled Isolated Execution Boundary  
**Production authorization:** NOT GRANTED  
**Policy:** Fail closed

## 1. Normative execution sequence

The isolated execution boundary MUST perform these checks in order. No provider credential may be resolved and no provider request may be dispatched until all applicable checks succeed.

1. **Verify signed evidence**
   - Verify the signature using an explicitly trusted issuer, key identifier, and pinned algorithm.
   - Validate issuer, audience, iat, nbf, and exp, including the configured clock-skew policy.
   - Reject unsigned, malformed, expired, not-yet-valid, revoked (where revocation is supported), unknown-key, or untrusted-issuer evidence.
2. **Validate exact request scope**
   - Compare signed claims with the verified workload identity and live request: tenant, environment, workload subject, provider, model, task type, tool/action/resource scope where applicable, policy ID/version, audience, and canonical request digest.
   - Do not accept broader caller-supplied parameters than the signed grant permits.
   - Canonicalize request fields under a versioned canonicalization contract before computing the digest.
3. **Atomically enforce jti replay protection and claim the operation**
   - Use a durable, strongly consistent store with a uniqueness constraint / conditional transaction.
   - A check-then-set sequence is prohibited.
   - Bind the jti to its issuer and authorization scope. Bind the idempotency record to tenant, verified workload identity, request digest, provider, model, task type, and policy version.
4. **Enforce idempotency and recovery semantics**
   - A repeated request with the same idempotency key and identical bound request returns the recorded result or operation status; it MUST NOT initiate a second provider dispatch.
   - A changed request under an existing idempotency key is rejected as an idempotency conflict.
   - A consumed jti presented with a different operation key is rejected as replay.
   - A retry after a pre-dispatch failure may be recovered only through an explicit, atomic, policy-approved recovery transition. A timeout after dispatch with uncertain provider outcome becomes OUTCOME_UNKNOWN; do not blindly dispatch again.
5. **Resolve credentials at the boundary**
   - Resolve or exchange short-lived, least-privilege provider credentials only after steps 1–4 pass.
   - Credential resolution MUST remain inside the Runtime Owner-controlled boundary.
   - Raw credentials, bearer tokens, and signing material MUST NOT enter general Orchestrator state, application logs, traces, or audit events.

## 2. Replay and idempotency state contract

The replay marker and operation claim MUST be committed atomically, or through an equivalent consistency protocol that guarantees a single execution claimant under concurrency. If the store cannot provide this guarantee, execution is denied.

Suggested operation states:

| State | Meaning | Same-key retry behavior |
|---|---|---|
| CLAIMED | Authorization and operation claim committed; dispatch not yet confirmed | Return status; do not create another claim |
| DISPATCHING | Provider dispatch is being initiated | Return in-progress status; no parallel dispatch |
| COMPLETED | Validated provider result durably recorded | Return stored result |
| FAILED_PRE_DISPATCH | Failure is proven to have occurred before provider dispatch | Controlled retry may reacquire dispatch ownership atomically |
| OUTCOME_UNKNOWN | Dispatch may have reached provider, but outcome is not known | Reconcile; no automatic redispatch unless provider-side idempotency makes it safe |
| REJECTED | Authorization, scope, replay, or policy check failed | Return rejection; never dispatch |

Required behavior:

- A new jti plus a new idempotency key may create a new operation after all authorization checks pass.
- A previously consumed jti plus a different idempotency key is REPLAY_DETECTED.
- The same idempotency key plus the same bound request retrieves the existing operation, even if the original token has already been consumed, subject to authenticated caller identity and the stored operation's access policy. It does not re-authorize a new provider dispatch.
- The same idempotency key plus a different bound request is IDEMPOTENCY_CONFLICT.
- A retryable recovery transition MUST be conditional on the prior state, operation owner, immutable request digest, and evidence that dispatch did not occur. Concurrent recovery attempts must have one atomic winner.
- If provider-side idempotency is unavailable, a timeout after dispatch cannot guarantee exactly-once external execution. Record OUTCOME_UNKNOWN and reconcile rather than claiming exactly-once behavior.

The jti replay retention period MUST cover token expiry plus the configured clock-skew and processing allowance. Store outages, uncertain transaction commits, and ambiguous recovery state are fail-closed.

## 3. Audit Event Contract

Every authorization decision and boundary outcome MUST emit a structured, correlated audit event, including ALLOW, DENY, ESCALATE, signature/scope rejection, replay rejection, idempotency conflict, credential-resolution denial, provider timeout/unknown outcome, and response-validation failure.

Minimum rejection event shape:

~~~json
{
  "event_type": "BOUNDARY_AUTHORIZATION_REJECTED",
  "tenant_id": "tenant-001",
  "workload_identity": "verified-workload-subject",
  "jti": "token-unique-id",
  "idempotency_key": "operation-unique-id",
  "request_digest": "sha256:...",
  "policy_version": "v2",
  "decision": "DENY",
  "reason_code": "REPLAY_DETECTED",
  "trace_id": "trace-uuid",
  "timestamp": "2026-12-12T13:00:38Z"
}
~~~

Field requirements:

- event_type: versioned event taxonomy, e.g. BOUNDARY_AUTHORIZATION_ALLOWED, BOUNDARY_AUTHORIZATION_REJECTED, BOUNDARY_ESCALATION, BOUNDARY_REPLAY_REJECTED, PROVIDER_OUTCOME_UNKNOWN, RESPONSE_VALIDATION_FAILED.
- tenant_id: canonical tenant identifier from verified context, never an untrusted display value.
- workload_identity: canonical verified subject or a stable privacy-preserving identifier.
- jti: authorization identifier; do not log the raw authorization token.
- idempotency_key: operation correlation identifier; use a keyed digest if the raw key is sensitive.
- request_digest: digest of the canonical, scope-bound request; do not log the request body.
- policy_version: exact policy version evaluated.
- decision: ALLOW, DENY, or ESCALATE, with operation outcome represented separately where needed.
- reason_code: stable machine-readable reason, not raw exception text.
- trace_id: validated distributed trace correlation identifier.
- timestamp: UTC RFC 3339 timestamp generated by the trusted boundary.

Additional recommended fields include event_id, schema_version, issuer, provider, model, task_type, operation_state, runtime_id, runtime_image_digest, source_commit_sha, verifier_version, replay_store_version, and correlation_id. Include only fields approved by the audit data-classification policy.

**Never log:** raw credentials, API keys, private keys, authorization bearer tokens, full signed evidence, raw prompts, raw provider responses, or sensitive provider exception messages. Sanitize and classify all fields before persistence. Audit delivery failure must not cause an unauthorized provider dispatch; the boundary must fail closed when required audit durability is part of the release policy.

## 4. Policy-to-execution binding

To prevent policy-to-execution drift:

- IPL authorization MUST bind the exact canonical request digest and scope into the externally signed authorization evidence.
- The runtime MUST recompute the digest from the actual request immediately before execution and compare it with the signed claim.
- Any mutation to provider, model, task, tenant, resource, tool/action, or security-relevant parameters invalidates the grant.
- The authorization issuer and runtime verifier MUST agree on canonicalization version and policy version.
- The Orchestrator may sequence work and carry opaque references, but cannot widen signed scope, mint trusted evidence, consume replay state, or resolve provider credentials.

## 5. Required security tests

Independent tests MUST exercise the actual isolated boundary and durable replay/idempotency implementation, not only mocks or in-process guards.

At minimum test:

1. Invalid signature, unknown issuer/key/algorithm, expired and not-yet-valid evidence.
2. Wrong tenant, subject, audience, environment, provider, model, task, policy version, resource scope, or request digest.
3. Request mutation after IPL authorization.
4. Concurrent duplicate jti submissions: exactly one atomic claim succeeds.
5. Same idempotency key and same request: no second provider dispatch; stored result/status is returned.
6. Same idempotency key and changed request: IDEMPOTENCY_CONFLICT.
7. Consumed jti with a different idempotency key: REPLAY_DETECTED.
8. Concurrent same-key retries and concurrent recovery attempts: at most one dispatch claimant.
9. Crash before dispatch, crash after dispatch, provider timeout, and uncertain transaction commit.
10. Replay-store, audit-store, issuer, verifier, key service, and credential-service outages.
11. Every denied case causes zero provider credential resolutions and zero provider invocations.
12. Audit events exist for DENY, ESCALATE, replay, idempotency conflict, unknown provider outcome, and response-validation failure, with secrets and sensitive content absent.

## 6. Release-state invariants

- M3_TESTS_PASS means only that the identified test suite passed against its stated target and revision.
- M3_PRODUCTION_ACCEPTANCE_PENDING remains the state while any M3.1–M3.6 gate is missing, unverified, expired, or rejected.
- M3_PRODUCTION_AUTHORIZED is possible only after independent Runtime Owner and Security Owner acceptance for the exact source commit, runtime image, configuration, and environment.
- No architecture document, PR comment, CI result, telemetry result, cloud identity token, or unit-test pass independently grants production authorization.
- All unknown states and enforcement failures deny provider execution.

This document specifies requirements; it does not claim that the controls have been implemented, independently tested, or accepted in production.
