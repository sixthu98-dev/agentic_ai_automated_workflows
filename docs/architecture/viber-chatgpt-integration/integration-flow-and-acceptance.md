# Viber Agent Integration Flow and Acceptance Criteria

- **Status:** Proposed
- **Date:** 2026-12-13
- **Related documents:** [ADR-001](./ADR-001-viber-chatgpt-integration.md), [Architecture Specification](./architecture-specification.md)

## 1. End-to-end flow

```mermaid
sequenceDiagram
  participant U as Viber User
  participant V as Viber Platform
  participant A as Channel Adapter / API
  participant I as Identity & Context
  participant P as IPL
  participant O as Orchestrator
  participant R as Agent Runtime
  participant G as Tool Governance Gateway
  participant M as Model / External Tool
  participant X as Response Validator
  participant D as State & Audit Store

  U->>V: Send message
  V->>A: Provider event
  A->>A: Verify provider contract, schema, replay, limits
  A->>I: Canonical message
  I->>I: Resolve principal, tenant, authorized context
  I->>P: Goal + context + policy inputs
  P-->>O: ALLOW / DENY / MODIFY / ESCALATE
  O->>R: Start/resume versioned run
  R->>M: Model inference
  opt External tool required
    R->>G: Proposed tool operation
    G->>P: Authorization and risk decision
    P-->>G: ALLOW / DENY / MODIFY / ESCALATE
    G->>M: Execute only if allowed
    M-->>G: Tool result
    G->>G: Validate response
    G-->>R: Validated result or failure
  end
  R->>X: Candidate response
  X->>P: Outbound policy check
  P-->>X: Delivery decision
  X->>D: Persist decision, state, audit
  X->>A: Approved channel payload
  A->>V: Send message
  V-->>A: Provider acknowledgement / error
  A->>D: Record delivery outcome
  V-->>U: Deliver response
```

The diagram describes the intended logical sequence. Provider-specific callback and acknowledgement mechanics must be adjusted to the verified Viber contract.

## 2. IPL decision outcomes

| Outcome | Meaning | Required handling |
|---|---|---|
| `ALLOW` | Proposed operation satisfies policy | Continue within the granted scope and limits. |
| `DENY` | Operation is prohibited or authorization is absent | Do not execute; record reason code. |
| `MODIFY` | Operation can proceed only after a constrained change | Apply the modification, then validate the resulting request before execution. |
| `ESCALATE` | Risk, ambiguity, or impact requires an authorized exception | Pause side effect; route through the defined human-authority workflow. |

No tool operation may bypass the gateway. An agent/model response is not an authorization token.

## 3. Acceptance criteria

### A. Provider contract and authentication
- [ ] Official Viber integration contract is identified, reviewed, and version-pinned in documentation.
- [ ] Inbound event authenticity is verified using the provider-supported mechanism.
- [ ] Invalid, missing, expired, or unverifiable credentials cause fail-closed rejection.
- [ ] Secrets are stored outside source control, scoped minimally, and have a rotation/revocation procedure.
- [ ] Provider retry and acknowledgement semantics are tested; no unsupported delivery guarantee is claimed.

### B. Identity and authorization
- [ ] Provider subject is explicitly bound to an internal principal and tenant.
- [ ] Unknown, unlinked, ambiguous, suspended, or cross-tenant identities are denied.
- [ ] Authorization is checked at ingress, context retrieval, every tool call, and outbound delivery where applicable.
- [ ] Tool scopes follow least privilege; model-generated requests cannot grant themselves privileges.
- [ ] Sensitive or irreversible actions follow policy-defined escalation and human-authority controls.

### C. Privacy and data protection
- [ ] Data inventory, purpose, lawful basis, retention, deletion, and user-facing disclosure are approved.
- [ ] Conversation context is tenant-isolated and limited to the minimum relevant data.
- [ ] Attachments are bounded, typed, and scanned before processing when supported.
- [ ] Logs and traces redact secrets and avoid unrestricted message-body capture.
- [ ] No secondary use or model-training use occurs without explicit approved authorization and disclosure.

### D. IPL governance and tool execution
- [ ] Every external API/MCP/tool operation—including model-provider inference and outbound Viber delivery—passes IPL decision-making and the Tool Governance Gateway before execution.
- [ ] Gateway evaluates identity, scope, input validity, risk, safety, impact, reversibility, and approval requirements.
- [ ] ALLOW / DENY / MODIFY / ESCALATE outcomes are represented with policy version and reason code.
- [ ] Tool responses are schema-validated and checked for size, provenance, and policy before entering context or state.
- [ ] IPL/policy unavailability or indeterminate decisions block side effects.

### E. Response validation and delivery
- [ ] Candidate response is validated for structure, content policy, destination, channel constraints, and size.
- [ ] Unauthorized, malformed, unsafe, or stale responses are not delivered.
- [ ] Outbound Viber API calls pass the governed gateway and are recorded with delivery outcome.
- [ ] Delivery retries are bounded and idempotent where the provider supports it.
- [ ] Uncertain delivery outcomes are reconciled before potentially duplicative retries.

### F. Failure handling and resilience
- [ ] Model/provider timeout, rate limit, and service errors produce explicit retryable/terminal states.
- [ ] Duplicate inbound events do not repeat side effects.
- [ ] Retry budgets, deadlines, payload limits, and per-principal rate limits are enforced.
- [ ] No success response is fabricated when model execution, tool execution, or delivery fails.
- [ ] Failure paths preserve enough audit evidence for diagnosis without leaking sensitive content.

### G. Auditability and state consistency
- [ ] Every processing run has stable event/run/trace identifiers.
- [ ] State transitions use version checks or equivalent concurrency control.
- [ ] Event, decision, tool outcome, response validation, and delivery outcome are correlated.
- [ ] Conversation History, Memory, Knowledge, Evidence, Agent State, and Run State remain distinct.
- [ ] Duplicate event handling is idempotent and verified with concurrency tests.
- [ ] Audit records are access-controlled, tamper-evident under policy, and retained per approved schedule.

## 4. Required test evidence

| Test class | Minimum evidence |
|---|---|
| Positive contract tests | Valid signed/authenticated event, valid identity binding, allowed response delivery. |
| Negative security tests | Invalid authenticity proof, unknown principal, cross-tenant context request, expired credential, unauthorized tool scope. |
| Replay/idempotency tests | Replayed event and concurrent duplicate delivery produce no duplicate side effect. |
| Governance tests | ALLOW, DENY, MODIFY, ESCALATE, policy unavailable, and invalid tool result cases. |
| Response tests | Malformed, oversized, unsafe, stale, and wrong-destination responses are rejected. |
| State tests | Expected-version conflict, retry recovery, and audit correlation are demonstrated. |
| Resilience tests | Model timeout, tool timeout, provider rate limit, and uncertain outbound acknowledgement are handled. |

Evidence must be machine-readable where practical and attached to the implementation PR. Documentation-only completion does not imply these runtime tests have passed.

## 5. Exit gates

1. **Discovery gate:** authoritative Viber contract and eligibility verified.
2. **Architecture gate:** data flow, threat model, privacy, and retention reviewed.
3. **Implementation gate:** adapter, identity binding, IPL, orchestration, gateway, and validators implemented on a feature branch.
4. **Verification gate:** positive, negative, replay, concurrency, and failure tests pass with retained evidence.
5. **Release gate:** operational monitoring, incident response, credential rotation, and rollback are approved.

## 6. Current status

This branch contains architecture documentation only. Provider-specific integration details remain unverified; no Viber API calls, runtime changes, credentials, or production behavior are implemented or claimed.


## 7. Provider verification evidence and review status (2026-12-13)

### Verified from official public documentation
- [x] Viber documents a native ChatGPT Tab / ChatGPT-powered experience. This is a Viber-operated product feature, not evidence of a third-party embedding API.
- [x] Viber documents a separate Bot/Public Account API.
- [x] Bot creation is on commercial terms since 2024-02-05; project eligibility and approval remain unverified.
- [x] API requests use the account token in `X-Viber-Auth-Token`.
- [x] Webhook callbacks use `X-Viber-Content-Signature`, documented as HMAC-SHA256 over callback JSON with the account token as key.
- [x] Webhook requires a valid trusted SSL certificate.
- [x] Callback retry behavior is documented as up to 10 attempts until HTTP 200.
- [x] Outbound `send_message` requires a subscribed valid recipient and has a 30 KB maximum total JSON request size.

### Security review — required design controls
- [ ] Verify the signature against the exact raw request body before JSON parsing; use constant-time comparison.
- [ ] Implement durable inbox deduplication using stable provider event/message identifiers and internal idempotency keys.
- [ ] Define a safe webhook acknowledgement boundary and test provider retry/reconciliation behavior.
- [ ] Keep the account token in managed secret storage; document rotation, revocation, access review, and incident response.
- [ ] Enforce subscription status, recipient binding, tenant isolation, outbound destination authorization, and serialized payload-size limits.
- [ ] Test invalid signatures, duplicate callbacks, delayed callbacks, revoked tokens, unsubscribed recipients, and uncertain outbound outcomes.

### Privacy review — required before implementation
- [ ] Obtain and review the commercial bot agreement and applicable data-processing terms.
- [ ] Document controller/processor roles, processing purposes, lawful basis, user notice/consent, and user rights.
- [ ] Confirm retention/deletion, data residency, subprocessors, support access, and breach-notification obligations.
- [ ] Confirm whether project data is used for model training or other secondary purposes; do not infer third-party bot treatment from Viber's native ChatGPT feature privacy article.
- [ ] Confirm regional eligibility and feature availability for intended users, including Myanmar, with Viber or an authorized partner.
- [ ] Complete a data-flow diagram and threat model covering Viber, the adapter, model provider, tools, logs, and persistence.

### Review disposition
- Provider documentation discovery: **Partially complete** — public Bot API basics and native ChatGPT feature existence are verified.
- Commercial/contractual verification: **Blocked / evidence required**.
- Security & privacy: **Preliminary desk review complete; formal review pending**.
- Architecture review: **Pending**.
- Runtime acceptance criteria: **Not run** — this PR is documentation-only.

### Official sources
- Viber AI on Viber: https://help.viber.com/hc/en-us/articles/31738053588509-AI-on-Viber
- Viber REST API: https://developers.viber.com/rest/
- Viber API documentation index: https://developers.viber.com/docs/all/
- Viber ChatGPT product page: https://www.viber.com/en/chatgpt/
