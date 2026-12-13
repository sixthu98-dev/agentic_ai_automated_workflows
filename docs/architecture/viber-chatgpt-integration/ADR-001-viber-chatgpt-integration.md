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

`Viber Client → Viber Platform Boundary → Channel Adapter / API Gateway → IPL Governance → Stateful Orchestrator → Agent Runtime → Tool Governance Gateway → Approved Model Provider / External Tools`

Outbound delivery follows a separately validated path:

`Agent Result → Response Validator → Channel Policy / Formatter → IPL Decision → Tool Governance Gateway → Viber Adapter → Viber Platform → User`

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


## Provider contract verification findings (2026-12-13)

Official Viber documentation confirms two distinct integration paths. They must not be conflated:

1. **Viber-native ChatGPT experience.** Viber documents a ChatGPT Tab and other ChatGPT-powered features provided through its own integration with OpenAI. Availability may vary by region and Viber version. This confirms the existence of a Viber product experience; it does not grant third-party developers access to that native tab or establish an API for embedding an equivalent tab.
2. **Independent Viber Bot API.** Viber documents a separate Bot/Public Account API. Bot creation has been on commercial terms since 2024-02-05. The documented integration requires an active bot, an account authentication token, and an HTTPS webhook.

Verified Bot API contract facts:
- Outbound API requests use the account-level `X-Viber-Auth-Token` header.
- Inbound callbacks carry `X-Viber-Content-Signature`, documented as HMAC-SHA256 over the callback JSON using the authentication token as key.
- Webhook URLs require a trusted, valid SSL certificate.
- Callback delivery is retried up to 10 times until HTTP 200, with documented exponential intervals. This is retry behavior, not an exactly-once guarantee.
- `send_message` is limited to subscribed users and has a documented 30 KB maximum total JSON request size.
- The documented token is an account authentication token; the reviewed Bot API pages do not establish OAuth scopes or per-user delegated authorization.

Security implementation implications:
- Verify callback authenticity against the exact received request body before trusting or processing the event; use constant-time signature comparison and never log the token.
- Add durable event deduplication and bounded processing because provider retries can repeat callbacks. Do not infer a provider replay-protection window that the documentation does not specify.
- Treat the account token as a high-impact secret; keep it in managed secret storage with restricted access and a documented rotation/revocation process.
- Model subscription state and outbound payload-size limits explicitly. Reconcile uncertain delivery rather than claiming exactly-once delivery.

Privacy boundary:
- Viber's AI-on-Viber support article describes data handling for Viber's native ChatGPT-powered features, including information sent to OpenAI, hashed Viber user identifiers, timestamps, approximate regional information, retention, and the distinction between connected ChatGPT accounts and anonymous use.
- Those statements apply to the native Viber AI experience described by that article. They must **not** be treated as the privacy, retention, or data-processing terms for a separately operated third-party Viber Bot. The independent bot integration still requires review of the applicable commercial agreement, data-processing terms, user notice/consent, retention/deletion, residency, and subprocessors.

Current gate result:
- Native ChatGPT feature existence: **Verified**.
- Independent Bot API existence and documented technical basics: **Verified**.
- Commercial eligibility/approval for this project: **Not verified**.
- Project-specific contractual permissions, data-processing terms, regional availability, quotas, and operational support: **Not verified**.
- Security/privacy review: **Preliminary document review only; formal approval pending**.
- Architecture review and acceptance verification: **Pending**.

### Official sources
- Viber AI on Viber (native ChatGPT features and data handling): https://help.viber.com/hc/en-us/articles/31738053588509-AI-on-Viber
- Viber REST API (authentication, webhook, message constraints, callbacks): https://developers.viber.com/rest/
- Viber Bot API documentation index (commercial bot creation terms): https://developers.viber.com/docs/all/
- Viber ChatGPT product page: https://www.viber.com/en/chatgpt/
