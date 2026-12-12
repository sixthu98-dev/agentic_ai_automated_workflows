"""Real OpenAI SDK + HTTPX2 MockTransport tests; no provider network calls."""
import json

import httpx2
import pytest
from openai import AuthenticationError

from ipl.governance import ModelAccessPolicy
from integrations.llm.perplexity_orchestrator import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    PerplexityOrchestratorProvider,
)
from orchestration.model_router import ModelRouteDenied, ModelRouter


DUMMY_API_KEY = "sk-test-only-not-a-provider-credential"


def completion_payload():
    return {
        "id": "chatcmpl-mock-001",
        "object": "chat.completion",
        "created": 1797062400,
        "model": DEFAULT_MODEL,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": "HTTP mock response"},
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": 4,
            "completion_tokens": 4,
            "total_tokens": 8,
        },
    }


def make_provider(handler):
    transport = httpx2.Client(transport=httpx2.MockTransport(handler))
    provider = PerplexityOrchestratorProvider(
        api_key=DUMMY_API_KEY,
        base_url=DEFAULT_BASE_URL,
        http_client=transport,
        max_retries=0,
    )
    return provider


def test_actual_openai_sdk_posts_to_perplexity_endpoint_and_parses_response():
    captured = []

    def handler(request):
        captured.append(request)
        return httpx2.Response(200, request=request, json=completion_payload())

    provider = make_provider(handler)
    try:
        result = provider.complete(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "Test the mocked SDK path."}],
            max_tokens=96,
        )
        assert result == "HTTP mock response"
        assert len(captured) == 1
        request = captured[0]
        assert request.method == "POST"
        assert str(request.url) == (
            f"{DEFAULT_BASE_URL}/chat/completions"
        )
        assert request.headers["authorization"] == f"Bearer {DUMMY_API_KEY}"
        assert request.headers["content-type"].startswith("application/json")
        body = json.loads(request.content)
        assert body == {
            "model": DEFAULT_MODEL,
            "max_tokens": 96,
            "messages": [{"role": "user", "content": "Test the mocked SDK path."}],
        }
    finally:
        provider.close()


def test_actual_openai_sdk_maps_mocked_401_to_authentication_error():
    captured = []

    def handler(request):
        captured.append(request)
        return httpx2.Response(
            401,
            request=request,
            json={
                "error": {
                    "message": "Mock credential rejected",
                    "type": "authentication_error",
                    "param": None,
                    "code": "invalid_api_key",
                }
            },
        )

    provider = make_provider(handler)
    try:
        with pytest.raises(AuthenticationError):
            provider.complete(
                messages=[{"role": "user", "content": "This request is mocked."}]
            )
        assert len(captured) == 1
        assert captured[0].url.host == "api.perplexity.ai"
    finally:
        provider.close()


def test_ipl_denial_prevents_actual_sdk_http_transport_invocation():
    captured = []

    def handler(request):
        captured.append(request)
        return httpx2.Response(200, request=request, json=completion_payload())

    provider = make_provider(handler)
    router = ModelRouter(
        policy=ModelAccessPolicy(
            allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})
        ),
        providers={"perplexity": provider},
    )
    try:
        with pytest.raises(ModelRouteDenied):
            router.complete(
                provider="perplexity",
                model="perplexity/not-allowlisted",
                messages=[{"role": "user", "content": "Must be denied before HTTP."}],
            )
        assert captured == []
    finally:
        provider.close()


def test_actual_sdk_mock_uses_only_local_transport():
    captured = []

    def handler(request):
        captured.append(request)
        return httpx2.Response(200, request=request, json=completion_payload())

    provider = make_provider(handler)
    try:
        assert provider.complete(
            messages=[{"role": "user", "content": "No external call."}]
        ) == "HTTP mock response"
        assert len(captured) == 1
        assert captured[0].url.scheme == "https"
        assert captured[0].url.host == "api.perplexity.ai"
    finally:
        provider.close()
