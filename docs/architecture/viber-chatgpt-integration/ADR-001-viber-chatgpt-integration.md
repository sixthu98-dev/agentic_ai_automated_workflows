# ADR-001: Viber–ChatGPT-Style AI Agent Integration

- **Status:** Proposed
- **Date:** 2026-12-13
- **Decision owners:** Architecture / Security / Product
- **Scope:** Documentation-only architecture proposal; no runtime integration is implemented by this ADR.

## Context

A Viber reference page (`https://www.viber.com/ai_agent_chat_gpt_tab`) was supplied as the initial product reference. The page could not be independently inspected to establish an authoritative API contract, partner program, webhook model, authentication method, or production availability. Accordingly, this ADR treats the URL as a discovery reference—not proof that Viber exposes a supported integration interface.

The target capability is a conversational AI experience reachable from Viber. The design must preserve platform boundaries, tenant isolation, user privacy, auditable state transitions, and the repository's governed execution model.

## Decision

Adopt a **channel-adapter architecture** in which Viber is an external communication channel, not the agent runtime or governance authority.

The proposed logical path is:

`Viber Client → Viber Platform Boundary → Channel Adapter / API Gateway → IPL Governance → Stateful Orchestrator → Agent Runtime / Model Provider`

Outbound delivery follows a separately validated path:

`Agent Result → Response Validator → Channel Policy / Formatter → Viber Adapter → Viber Platform → User`

All outbound calls to Viber and all other external tools must pass the IPL decision process and the Orchestrator-integrated Tool Governance Gateway before execution. The gateway evaluates identity, authorization scope, input, risk, safety, impact, reversibility, and approval requirements. Tool responses are validated after execution before they can influence state or be delivered.

## Architectural invariants

1. **IPL is system-wide intelligence and governance substrate.** It is not an agent and is not a node inside an agent loop.
2. **Database is a persistence substrate.** It is not Memory, Knowledge, Evidence, or State. Persist facts, evidence references, events, agent/run state, tool results, versions, and audit records as distinct record types.
3. Keep `Data ≠ Facts ≠ Evidence ≠ Knowledge` and `Memory ≠ Conversation History ≠ State`.
4. Apply tenant and user authorization at ingress and again at each protected operation; do not infer authorization from a Viber user identifier alone.
5. Treat inbound messages and attachments as untrusted input. Apply schema, size, content, replay, and abuse controls before agent execution.
6. Do not expose provider credentials, internal prompts, tool outputs, or another user's conversation context to the channel.
7. HITL is an exception path for elevated-risk or ambiguous actions, not a mandatory approval for every ordinary response.
8. Fail closed when identity, policy, provider contract, or tool authorization cannot be verified.

## Options considered

| Option | Assessment |
|---|---|
| Put agent logic directly in a Viber bot handler | Rejected: couples channel transport to reasoning, state, and policy; weakens reuse and governance. |
| Let the model call Viber APIs directly | Rejected: bypasses centralized authorization, tool governance, and response validation. |
| Channel adapter + IPL + Orchestrator + governed tool gateway | **Selected:** separates transport, intelligence, execution, and persistence while preserving auditability. |

## Consequences

### Positive
- Viber remains replaceable as a channel; the agent and governance layers can serve other channels.
- Tool execution and outbound delivery have explicit authorization and audit boundaries.
- Conversation state, evidence, and knowledge can be managed independently.

### Costs and constraints
- Requires a maintained channel adapter, identity mapping, delivery retry strategy, and provider-contract verification.
- End-to-end delivery semantics depend on the actual Viber interface and must be confirmed before implementation.
- Additional policy and validation stages add latency and operational complexity.

## Assumptions and unresolved decisions

The following are **not established by the supplied reference** and must be verified with current Viber documentation or an authorized partner contact before implementation:

- Supported bot/business account model and eligibility.
- Official API endpoints, webhook registration, event signatures, and delivery acknowledgements.
- OAuth/token issuance, credential rotation, scopes, rate limits, and message quotas.
- Supported message types, attachment limits, retention, and data-processing terms.
- Whether the named ChatGPT integration is a Viber-native feature, a partner integration, or a product announcement.

No endpoint, SDK, authentication scheme, or delivery guarantee is prescribed until these items are verified.

## Rollout gates

1. Verify official Viber integration documentation and contractual permissions.
2. Approve data-flow, privacy, retention, and threat-model reviews.
3. Define identity binding and tenant isolation tests.
4. Implement adapter and governed outbound tool contract on a feature branch.
5. Demonstrate negative authorization tests, replay protection, response validation, and audit evidence.
6. Enable production traffic only after security and operational acceptance.

## References

- Viber reference supplied for discovery: https://www.viber.com/ai_agent_chat_gpt_tab
- Repository governance baseline: IPL decision-making and Orchestrator-integrated Tool Governance Gateway invariants.
