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


## Actual SDK HTTP mock verification

The provider accepts an optional injected `http_client` so the actual OpenAI SDK can be exercised with an HTTPX2 `MockTransport`. The SDK constructs the HTTP request, attaches the bearer header, serializes the chat-completions payload, parses the response, and raises its native authentication exception for a mocked 401 response. IPL route denial is tested before the mock transport is invoked.

CI pins `openai==3.66.0` and `httpx2==2.18.1`. The tests use a synthetic test-only API-key string and an in-process transport; they do not resolve production credentials or make a live provider call.

Evidence classification:
- SDK HTTP mock path: testable / CI-verifiable.
- Live provider connectivity: NOT PERFORMED.
- Runtime credential verification: PENDING.
- Production runtime acceptance: NOT APPROVED.
