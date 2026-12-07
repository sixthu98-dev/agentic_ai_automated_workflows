# IPL + Tool Governance Gateway

## Status and scope

This is a dependency-light reference implementation of a fail-closed tool-execution boundary. It is an application-layer control, not a replacement for provider-side permissions, branch protection, or identity-provider authorization.

The current prototype uses injected adapters and an in-memory audit sink. It does not connect to GitHub, MCP, OAuth/OIDC, a database, or a production approval service.

## Governed execution sequence

`Audit → Validate → Authorize → Execute → Verify`

1. **Audit** — record a metadata-only decision event. Do not persist credentials, raw payloads, or tool response bodies in audit metadata.
2. **Validate** — check authenticated identity, tool allowlist, resource scope, capability, JSON-safe input, and input size.
3. **Authorize** — return `ALLOW`, `DENY`, `MODIFY`, or `ESCALATE`. Missing or unknown authorization fails closed.
4. **Execute** — invoke the injected tool adapter only for `ALLOW` or `MODIFY`. For `MODIFY`, execute only the policy-transformed payload.
5. **Verify** — validate response serialization and size before returning the result; record success or rejection.

## Policy boundaries

- Identity must be authenticated.
- Resource access requires an exact resource grant or an explicit `*` grant.
- Capability requires `tool:action` or an explicit `*` grant.
- The tool must be in the configured allowlist.
- High-risk or irreversible operations require an approval flag by default.
- Invalid, non-JSON-safe, or oversized input is denied.
- Invalid tool output is rejected after execution.
- Audit metadata excludes request payloads, credentials, and response bodies.

## Minimal integration example

```python
from ipl_gateway import (
    Identity, IPLDecisionEngine, PolicyConfig, ToolGovernanceGateway,
    ToolRequest,
)
from ipl_gateway.gateway import InMemoryAuditSink

engine = IPLDecisionEngine(PolicyConfig(allowed_tools=frozenset({"github"})))
audit = InMemoryAuditSink()
gateway = ToolGovernanceGateway(
    engine,
    executor=my_github_adapter,
    audit_sink=audit,
)
request = ToolRequest(
    request_id="run-123",
    identity=Identity(
        subject="agent:release",
        authenticated=True,
        allowed_resources=frozenset({"repo:owner/project"}),
        permissions=frozenset({"github:create_file"}),
    ),
    tool_name="github",
    resource="repo:owner/project",
    action="create_file",
    payload={"path": "docs/change.md", "content": "proposal"},
)
result = gateway.execute(request)
```

## Production hardening required

Before connecting real tools:

- Derive identity and approval from verified, trusted authentication/approval contexts. Do not trust caller-supplied booleans as proof of approval.
- Replace the in-memory sink with durable, append-only audit storage and define retention/access controls.
- Load policy from a controlled policy store with versioning and review.
- Add per-tool input/output schemas, idempotency, timeouts, rate limits, and cancellation.
- Add adapter-specific authorization and postcondition verification.
- Protect against concurrent state changes and replay.
- Add secret redaction and structured error classification.
- Add integration, property-based, fault-injection, and system-level evaluation tests.

## Explicit non-goals

This reference does not implement OAuth/OIDC/JWS validation, MCP session management, PostgreSQL persistence, distributed transactions, production human-approval workflows, or organization-wide GitHub authorization. These are separate integration stages.
