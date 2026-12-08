from types import SimpleNamespace

import pytest

from ipl.governance import ModelAccessPolicy
from integrations.llm.perplexity_orchestrator import (
    API_KEY_ENV,
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    PerplexityOrchestratorProvider,
)
from orchestration.model_router import ModelRouteDenied, ModelRouter


class FakeClient:
    def __init__(self, content="CAP theorem answer"):
        self.content = content
        self.calls = []

        def create(**kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))]
            )

        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=create)
        )


def test_provider_uses_openai_compatible_chat_completions_contract():
    client = FakeClient()
    provider = PerplexityOrchestratorProvider(client=client)
    messages = [{"role": "user", "content": "Explain CAP theorem."}]

    result = provider.complete(model=DEFAULT_MODEL, messages=messages, max_tokens=128)

    assert result == "CAP theorem answer"
    assert client.calls == [
        {"model": DEFAULT_MODEL, "max_tokens": 128, "messages": messages}
    ]


def test_provider_requires_api_key_without_injected_client(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    with pytest.raises(ValueError, match=API_KEY_ENV):
        PerplexityOrchestratorProvider()


def test_provider_rejects_invalid_request_values():
    provider = PerplexityOrchestratorProvider(client=FakeClient())
    with pytest.raises(ValueError, match="model"):
        provider.complete(model=" ", messages=[{"role": "user", "content": "x"}])
    with pytest.raises(ValueError, match="max_tokens"):
        provider.complete(messages=[{"role": "user", "content": "x"}], max_tokens=True)
    with pytest.raises(ValueError, match="messages"):
        provider.complete(messages=[])


def test_provider_rejects_malformed_response():
    malformed = SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(choices=[]))
    ))
    provider = PerplexityOrchestratorProvider(client=malformed)
    with pytest.raises(RuntimeError, match="response"):
        provider.complete(messages=[{"role": "user", "content": "x"}])


def test_ipl_denies_unlisted_provider_model_before_execution():
    client = FakeClient()
    provider = PerplexityOrchestratorProvider(client=client)
    router = ModelRouter(
        policy=ModelAccessPolicy(
            allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
        ),
        providers={"perplexity": provider},
    )

    with pytest.raises(ModelRouteDenied, match="denied"):
        router.complete(
            provider="perplexity",
            model="perplexity/unapproved-model",
            messages=[{"role": "user", "content": "x"}],
        )

    assert client.calls == []


def test_router_denies_unknown_provider_even_when_policy_lists_route():
    router = ModelRouter(
        policy=ModelAccessPolicy(
            allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
        ),
        providers={},
    )
    with pytest.raises(ModelRouteDenied, match="not registered"):
        router.complete(
            provider="perplexity",
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
        )


def test_router_authorizes_then_dispatches_to_selected_provider():
    client = FakeClient()
    provider = PerplexityOrchestratorProvider(client=client)
    router = ModelRouter(
        policy=ModelAccessPolicy(
            allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
        ),
        providers={"perplexity": provider},
    )

    result = router.complete(
        provider="perplexity",
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": "Explain CAP theorem."}],
        max_tokens=256,
    )

    assert result == "CAP theorem answer"
    assert client.calls[0]["model"] == DEFAULT_MODEL
    assert client.calls[0]["max_tokens"] == 256


def test_router_validates_token_limit_after_governance():
    router = ModelRouter(
        policy=ModelAccessPolicy(
            allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
        ),
        providers={"perplexity": PerplexityOrchestratorProvider(client=FakeClient())},
    )
    with pytest.raises(ValueError, match="max_tokens"):
        router.complete(
            provider="perplexity",
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
            max_tokens=0,
        )


def test_provider_default_endpoint_is_perplexity_orchestrator():
    assert DEFAULT_BASE_URL == "https://api.perplexity.ai/orchestrator/v1"
