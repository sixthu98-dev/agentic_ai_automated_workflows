# Perplexity Orchestrator Provider

## Architecture

```text
Application
  -> Orchestrator / ModelRouter
       -> IPL ModelAccessPolicy
            -> ALLOW: provider/model pair is explicitly allowlisted
            -> DENY: unknown or malformed route; provider is not invoked
       -> PerplexityOrchestratorProvider
            -> OpenAI Python SDK-compatible chat.completions.create
            -> https://api.perplexity.ai/orchestrator/v1
```

The adapter is an integration component, not a governance authority. Call it through `ModelRouter`; the router evaluates IPL policy before dispatching to the registered provider. The allowlist is explicit and fail-closed.

## Runtime configuration

Set `PERPLEXITY_API_KEY` in the process environment or secret manager. Do not put the key in source files, repository variables that are readable by untrusted workflows, test fixtures, or logs.

Install the OpenAI-compatible SDK in the application runtime:

```bash
python -m pip install openai
```

The SDK import is lazy, so importing the adapter and running its injected-client unit tests does not require the SDK or a live API key.

## Example

```python
import os

from ipl.governance import ModelAccessPolicy
from integrations.llm.perplexity_orchestrator import (
    DEFAULT_MODEL,
    PerplexityOrchestratorProvider,
)
from orchestration.model_router import ModelRouter

provider = PerplexityOrchestratorProvider(
    api_key=os.environ["PERPLEXITY_API_KEY"]
)
router = ModelRouter(
    policy=ModelAccessPolicy(
        allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
    ),
    providers={"perplexity": provider},
)

answer = router.complete(
    provider="perplexity",
    model=DEFAULT_MODEL,
    messages=[
        {"role": "user", "content": "Explain the CAP theorem in two sentences."}
    ],
    max_tokens=2048,
)
print(answer)
```

## Scope and limitations

- The adapter preserves the OpenAI SDK chat-completions request shape used by the supplied integration example.
- Provider/model authorization is performed by the IPL policy before network dispatch.
- Unit tests use an injected fake client; they verify request shape, response validation, route denial and dispatch without making external network calls.
- This change does not claim a live Perplexity API call has succeeded. A live smoke test requires a separately provisioned secret and explicit runtime execution.
- Timeouts, retries, streaming, usage accounting and durable request/audit persistence remain separate follow-up capabilities; they are not silently implied by this adapter.

## Traceability

| Requirement ID | Test ID | Implementation | Verification |
|---|---|---|---|
| PXP-REQ-01 | PXP-TC-01 | OpenAI-compatible chat-completions adapter | `test_provider_uses_openai_compatible_chat_completions_contract` |
| PXP-REQ-02 | PXP-TC-02 | Fail when `PERPLEXITY_API_KEY` is missing | `test_provider_requires_api_key_without_injected_client` |
| PXP-REQ-03 | PXP-TC-03 | Validate model, token limit and messages | `test_provider_rejects_invalid_request_values` |
| PXP-REQ-04 | PXP-TC-04 | Reject malformed provider responses | `test_provider_rejects_malformed_response` |
| PXP-REQ-05 | PXP-TC-05 | Deny unallowlisted provider/model pairs before dispatch | `test_ipl_denies_unlisted_provider_model_before_execution` |
| PXP-REQ-06 | PXP-TC-06 | Deny unregistered providers | `test_router_denies_unknown_provider_even_when_policy_lists_route` |
| PXP-REQ-07 | PXP-TC-07 | Authorize then dispatch to the registered provider | `test_router_authorizes_then_dispatches_to_selected_provider` |
| PXP-REQ-08 | PXP-TC-08 | Validate token limits after route authorization | `test_router_validates_token_limit_after_governance` |
| PXP-REQ-09 | PXP-TC-09 | Pin the supplied Orchestrator endpoint | `test_provider_default_endpoint_is_perplexity_orchestrator` |

The provider unit suite is `tests/test_perplexity_provider_adapter.py`. The focused CI gate is
`perplexity_provider_adapter` and its JUnit evidence is
`artifacts/test-evidence/perplexity-provider-adapter.xml`.
