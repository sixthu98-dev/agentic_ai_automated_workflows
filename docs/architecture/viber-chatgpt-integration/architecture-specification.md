# Viber–ChatGPT-Style Agent Integration — Architecture Specification

- **Status:** Proposed / not implementation-ready until provider contract verification
- **Version:** 0.1.0
- **Date:** 2026-12-13
- **Related decision:** [ADR-001](./ADR-001-viber-chatgpt-integration.md)

## 1. Purpose and scope

Define a provider-neutral architecture for exposing a governed conversational AI capability through Viber. This document describes logical components and contracts. It does not assert that the supplied Viber reference establishes a public API or that any particular endpoint, webhook, SDK, or authentication mechanism is available.

**In scope:** channel ingress/egress, identity mapping, API boundary, context assembly, IPL governance, orchestration, agent/model execution, tool governance, response validation, state and audit persistence, security controls.

**Out of scope:** implementation code, production credentials, final provider-specific schemas, commercial eligibility, and unverified Viber API details.

## 2. Logical architecture

```mermaid
flowchart LR
  U[User / Viber Client] --> VP[Viber Platform]
  VP --> CA[Channel Adapter]
  CA --> API[Ingress API Gateway]
  API --> ID[Identity & Tenant Resolver]
  ID --> CTX[Context Assembly]
  CTX --> IPL[IPL Governance]
  IPL --> ORCH[Stateful Orchestrator]
  ORCH --> AR[Agent Runtime]
  AR --> LLM[Approved Model Provider]
  AR --> TGW[Tool Governance Gateway]
  TGW --> EXT[Authorized External Tools]
  EXT --> TGW
  LLM --> RV[Response Validator]
  TGW --> RV
  RV --> ST[State & Audit Persistence]
  RV --> OUT[Outbound Policy / Formatter]
  OUT --> CA
  CA --> VP
  VP --> U
```

The diagram is logical. The actual deployment topology, trust zones, and provider interfaces must be decided during implementation design.

## 3. Component responsibilities

| Component | Responsibility | Security / correctness boundary |
|---|---|---|
| Viber Platform | External channel transport and user-facing delivery | External trust boundary; behavior must be verified against official provider documentation. |
| Channel Adapter | Translate provider events into canonical internal messages; format outbound messages | No policy decisions, model execution, or direct database access. |
| Ingress API Gateway | Validate transport envelope, request size, rate, replay/idempotency metadata | Reject malformed, oversized, unauthenticated, or replayed requests. |
| Identity & Tenant Resolver | Bind provider subject to an internal principal and tenant | Provider identifier alone is not sufficient proof of authorization. |
| Context Assembly | Retrieve only authorized conversation context and relevant evidence | Enforce tenant, user, purpose, retention, and provenance constraints. |
| IPL Governance | Evaluate goal, context, policy, risk, safety, and decision boundaries | Produce ALLOW / DENY / MODIFY / ESCALATE with reason and policy version. |
| Stateful Orchestrator | Coordinate lifecycle, agent steps, retries, deadlines, and state transitions | Enforce legal transitions and idempotent execution; no implicit tool privilege. |
| Agent Runtime | Perform bounded reasoning using approved model and declared capabilities | Model output is untrusted until validated; no direct privileged I/O. |
| Tool Governance Gateway | Mediate every external API/MCP/tool operation, including model-provider requests and outbound Viber delivery | IPL pre-execution authorization plus post-execution response validation; no direct agent-runtime or formatter egress. |
| Response Validator | Validate structure, content policy, destination, size, and delivery eligibility | Reject malformed, unsafe, stale, or unauthorized output. |
| State & Audit Persistence | Persist events, run state, evidence references, tool outcomes, versions, and audit records | Database remains persistence substrate; enforce tenant isolation and retention. |
| Outbound Policy / Formatter | Apply channel-specific formatting and delivery constraints | Only validated, authorized content may be sent. |

## 4. Canonical message contract

Use a provider-neutral envelope internally. Provider-specific payloads remain isolated in the adapter.

| Field | Type | Requirement |
|---|---|---|
| `event_id` | string | Required; provider event identifier or generated stable idempotency key. |
| `tenant_id` | string | Required after trusted identity resolution. |
| `principal_id` | string | Required internal user/service principal. |
| `channel` | enum | `viber` for this adapter. |
| `conversation_id` | string | Required opaque internal conversation key; do not assume provider IDs are globally unique. |
| `message_id` | string | Required canonical message identifier. |
| `received_at` | timestamp | Required UTC timestamp. |
| `content` | object | Typed text/attachment reference; bounded and schema-validated. |
| `trace_id` | string | Required correlation identifier. |
| `policy_context` | object | Resolved policy version and applicable authorization context. |

Do not place access tokens, secrets, raw credentials, or unnecessary personal data in this envelope or its logs.

## 5. Processing lifecycle

1. Receive provider event at the adapter boundary.
2. Verify provider authenticity using the provider-supported mechanism once confirmed; validate envelope and replay/idempotency controls.
3. Resolve provider subject to an internal principal and tenant. Reject unknown or ambiguous bindings.
4. Normalize the message and assemble only authorized context.
5. Ask IPL to evaluate the goal, context, applicable policies, risk, and permitted decision boundary.
6. Orchestrator creates or resumes a versioned run and invokes the bounded Agent Runtime.
7. For every external operation—including model inference, external tools, and outbound Viber delivery—the Tool Governance Gateway obtains the IPL decision and performs pre-execution checks, returning ALLOW, DENY, MODIFY, or ESCALATE. After execution, validate the result before it re-enters context, state, or delivery.
8. Validate the final response for schema, safety, policy, provenance, destination, and channel constraints.
9. Persist the event, state transition, decision, evidence references, and outcome with correlation identifiers.
10. Deliver through the adapter only after outbound authorization and response validation; record provider acknowledgement or classified failure.

## 6. State and persistence model

Keep the following concepts distinct:

- **Conversation History:** ordered user/assistant message records.
- **Memory Objects:** curated, policy-governed information eligible for later context use.
- **Knowledge Records:** validated knowledge with provenance and version.
- **Evidence:** source references and validation metadata supporting claims.
- **Agent State:** bounded runtime state for a particular agent.
- **Run State:** orchestration lifecycle, checkpoint, retries, and transition version.
- **Audit Records:** immutable or append-only decision and operation records.

The database stores these records; it does not make them interchangeable. Suggested lifecycle:

`Data → Evidence → Fact → Validation → Knowledge → Memory → Context → Decision → Action → Result/Event → State Update → Persistence → Next Loop`

State transitions should use optimistic concurrency or an equivalent compare-and-set contract (for example, expected version). Duplicate provider events must not create duplicate agent actions or duplicate outbound sends.

## 7. Security and privacy requirements

### Identity and authorization
- Verify inbound event authenticity according to the confirmed provider contract.
- Bind external subject identifiers to internal principals using a controlled enrollment/linking flow.
- Enforce tenant isolation at every read/write and tool invocation.
- Apply least privilege and explicit scopes; unknown identity or scope means DENY.
- Re-evaluate authorization for sensitive operations and before outbound delivery.

### Data protection
- Minimize collected content and attachment metadata.
- Define retention and deletion rules before launch; do not assume Viber retention equals internal retention.
- Encrypt transport and stored sensitive data using approved organizational controls.
- Redact credentials and sensitive content from telemetry.
- Do not use conversation content for model training or secondary purposes without an explicitly approved lawful basis and user-facing disclosure.

### Abuse and resilience
- Apply rate limits, payload-size limits, content-type validation, malware scanning for supported attachments, replay protection, and abuse monitoring.
- Bound model/tool timeouts, token budgets, retries, and per-user resource consumption.
- Use idempotency keys and a durable delivery/outbox strategy for outbound messages.
- Fail closed on invalid signatures, expired credentials, policy lookup failures, unknown provider events, and invalid tool results.

## 8. Failure semantics

| Failure | Required behavior |
|---|---|
| Provider authenticity cannot be verified | Reject event; record security event without processing content. |
| Identity mapping absent or ambiguous | Deny; do not create a privileged or shared fallback identity. |
| IPL unavailable or policy indeterminate | Fail closed; no tool execution or outbound side effect. |
| Model timeout / provider error | Mark run retryable or failed according to bounded retry policy; do not fabricate success. |
| Tool denied or escalated | Do not execute; return safe explanation or route to an approved human exception workflow. |
| Tool result invalid | Quarantine result; do not add it to trusted context or state. |
| Duplicate inbound event | Return/retain prior processing outcome; do not repeat side effects. |
| Outbound delivery uncertain | Use provider-supported idempotency/acknowledgement where available; reconcile before retrying. |

## 9. Observability and audit

Every request/run should carry a correlation/trace identifier. Record:
- event and run identifiers, tenant/principal references, timestamps, and state versions;
- policy decision, policy version, reason code, and escalation disposition;
- model/provider identifier and bounded execution metadata (not hidden reasoning);
- tool name, normalized input digest, authorization outcome, result status, and validation outcome;
- outbound delivery attempt and provider acknowledgement/failure classification.

Audit records must be access-controlled, tamper-evident under the platform's audit policy, and subject to approved retention. Do not log full secrets or unrestricted message bodies by default.

## 10. Deployment boundaries

Recommended separation:
- public ingress / channel adapter zone;
- internal application and orchestration zone;
- restricted IPL and Tool Governance Gateway zone;
- model-provider and external-tool egress zone;
- persistence and audit zone.

Network policy should deny direct egress from the Agent Runtime, model adapters, and outbound formatter to arbitrary destinations. All external egress—including model-provider requests, tools, and Viber delivery—is mediated by the Tool Governance Gateway. Secrets are supplied through a managed secret store and rotated; they are never committed to the repository.

## 11. Provider verification checklist

Before implementation, capture evidence for:
- official Viber product/API documentation and permitted integration type;
- webhook/event authenticity and retry behavior;
- authentication, scopes, token lifetime, rotation, and revocation;
- supported payload types, size limits, quotas, and rate limits;
- delivery acknowledgement, idempotency, and error semantics;
- privacy, data processing, residency, retention, and deletion obligations.

Each verified item should cite its authoritative source and verification date. Unverified items remain explicit blockers, not assumptions.

## 12. Implementation exit criteria

Implementation may begin only after provider contract and privacy/security gates are approved. Production readiness additionally requires passing the acceptance criteria in [integration flow and acceptance criteria](./integration-flow-and-acceptance.md).


## 13. Verified provider interface profile (2026-12-13)

This section describes the independently operated **Viber Bot API** only. It is not an implementation contract for Viber's native ChatGPT Tab.

| Concern | Verified documentation fact | Architecture requirement |
|---|---|---|
| Eligibility | Bot creation is on commercial terms (since 2024-02-05) | Obtain written eligibility/approval and applicable commercial terms before implementation. |
| Authentication | Account token in `X-Viber-Auth-Token` for API requests | Store as a high-impact secret; no source-control or log exposure. |
| Webhook transport | Trusted HTTPS certificate required | TLS termination and certificate lifecycle must be approved. |
| Callback authenticity | `X-Viber-Content-Signature` is HMAC-SHA256 using the account token and callback JSON | Verify signature over the exact received body before parsing/trusting; constant-time comparison. |
| Callback retry | Up to 10 retries until HTTP 200, with documented exponential intervals | Durable inbox/idempotency; duplicate-safe processing; do not promise exactly-once. |
| Outbound recipient | `send_message` requires a subscribed valid user | Track subscription state and reject unauthorized/unsubscribed destinations. |
| Outbound payload | Maximum total JSON request size is 30 KB | Enforce a conservative serialized-size limit before egress. |
| OAuth/scopes | Not established by the reviewed Bot API pages | Do not invent OAuth scopes or delegated user authorization; verify any additional contract separately. |

### Native ChatGPT Tab is a separate product path

Viber's support documentation confirms a dedicated ChatGPT Tab and ChatGPT-powered features, subject to Viber version and regional availability. It does not document a public third-party API for embedding or controlling that native tab. Therefore:
- Treat native ChatGPT Tab as a Viber-operated product capability.
- Treat the Bot API as the candidate external channel integration for this repository.
- Do not claim that a custom bot reproduces Viber's native ChatGPT Tab or receives its internal integration privileges.

### Privacy and security review — preliminary findings

1. The Viber native AI privacy article describes processing for Viber's own ChatGPT features. Its statements about model-training use and retention cannot be generalized to a third-party bot.
2. The third-party bot path needs its own data inventory, purpose limitation, user-facing notice/consent, lawful basis, retention/deletion schedule, residency/subprocessor review, and contractual data-processing assessment.
3. Inbound callback signature verification, replay/deduplication, tenant binding, subscription checks, token custody, payload bounds, outbound destination validation, and audit correlation are mandatory controls.
4. The provider retry schedule means callback delivery can repeat. The system must acknowledge only after durable acceptance, or otherwise implement a safe reconciliation strategy; final acknowledgement behavior must be validated against the actual provider contract.
5. No project-specific bot approval, commercial terms, rate limits/quotas, data-processing agreement, or regional eligibility has been supplied or verified.

This is a desk review of public documentation, not legal advice, a penetration test, or formal security/privacy approval.
