from types import SimpleNamespace

import pytest

from ipl.governance import ModelAccessPolicy
from ipl.model_authorization import ModelAuthorizationIssuer, authorized_model_execution, canonical_request_digest
from ipl.model_policy_v2 import TaskAwareModelPolicy
from integrations.llm.model_telemetry import ModelTelemetry, ProviderExecutionError
from integrations.llm.perplexity_orchestrator import (
    API_KEY_ENV, DEFAULT_BASE_URL, DEFAULT_MODEL, PerplexityOrchestratorProvider,
)
from integrations.llm.provider_authorization_guard import require_authorized_provider_call
from integrations.llm.response_validator import ResponseValidationError
from orchestration.model_router import ModelRouteDenied, ModelRouter


class FakeClient:
    def __init__(self, content="CAP theorem answer", response=None, error=None):
        self.calls = []
        def create(**kwargs):
            self.calls.append(kwargs)
            if error:
                raise error
            return response if response is not None else SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content=content), finish_reason="stop"
                )],
                status="completed", error=None, incomplete_details=None,
            )
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def make_router(client=None, *, task_policy=None, telemetry=None):
    provider = PerplexityOrchestratorProvider(
        client=client or FakeClient(), telemetry=telemetry,
    )
    policy = ModelAccessPolicy(allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)}))
    return ModelRouter(
        policy=policy, providers={"perplexity": provider}, task_policy=task_policy,
    )


def test_router_authorizes_then_dispatches_and_preserves_result():
    client = FakeClient()
    result = make_router(client).complete(
        provider="perplexity", model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": "Explain CAP theorem."}], max_tokens=128,
    )
    assert result == "CAP theorem answer"
    assert client.calls == [{
        "model": DEFAULT_MODEL, "max_tokens": 128,
        "messages": [{"role": "user", "content": "Explain CAP theorem."}],
    }]


def test_direct_adapter_call_without_authorization_is_denied_before_provider():
    client = FakeClient()
    provider = PerplexityOrchestratorProvider(client=client)
    with pytest.raises(PermissionError, match="direct provider invocation"):
        provider.complete(messages=[{"role": "user", "content": "x"}])
    assert client.calls == []


def test_missing_authorization_evidence_is_denied():
    with pytest.raises(PermissionError, match="direct provider invocation"):
        require_authorized_provider_call(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}], max_tokens=32,
        )


@pytest.mark.parametrize("field,value", [
    ("provider", "other"), ("model", "other-model"), ("task_type", "embedding"),
    ("request_digest", "0" * 64), ("policy_version", "stale-policy"),
])
def test_mismatched_authorization_evidence_is_denied(field, value):
    messages = [{"role": "user", "content": "x"}]
    values = {
        "provider": "perplexity", "model": DEFAULT_MODEL,
        "task_type": "chat_completion",
        "request_digest": canonical_request_digest(
            provider="perplexity", model=DEFAULT_MODEL, messages=messages,
            max_tokens=32, task_type="chat_completion",
        ),
        "policy_version": "policy-v2",
    }
    values[field] = value
    issuer = ModelAuthorizationIssuer()
    evidence = issuer.issue(**values)
    with authorized_model_execution(evidence):
        with pytest.raises(PermissionError):
            require_authorized_provider_call(
                provider="perplexity", model=DEFAULT_MODEL, messages=messages,
                max_tokens=32, task_type="chat_completion",
            )


def test_expired_authorization_evidence_is_denied():
    messages = [{"role": "user", "content": "x"}]
    digest = canonical_request_digest(
        provider="perplexity", model=DEFAULT_MODEL, messages=messages,
        max_tokens=32, task_type="chat_completion",
    )
    evidence = ModelAuthorizationIssuer(ttl_seconds=0.000001).issue(
        provider="perplexity", model=DEFAULT_MODEL, task_type="chat_completion",
        request_digest=digest, policy_version="policy-v2",
    )
    import time
    time.sleep(0.002)
    with authorized_model_execution(evidence):
        with pytest.raises(PermissionError, match="expired"):
            require_authorized_provider_call(
                provider="perplexity", model=DEFAULT_MODEL, messages=messages,
                max_tokens=32,
            )


def test_unknown_task_type_is_denied_before_provider_call():
    client = FakeClient()
    router = make_router(client)
    with pytest.raises(ModelRouteDenied):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}], task_type="unregistered_task",
        )
    assert client.calls == []


@pytest.mark.parametrize("outcome", ["DENY", "ESCALATE"])
def test_non_allow_ipl_outcomes_never_call_provider(outcome):
    class DenyPolicy:
        allowed_routes = frozenset({("perplexity", DEFAULT_MODEL)})
        def evaluate(self, **kwargs):
            from ipl.governance import GovernanceDecision
            return GovernanceDecision(outcome, "policy test")
    client = FakeClient()
    router = ModelRouter(policy=DenyPolicy(), providers={"perplexity": PerplexityOrchestratorProvider(client=client)})
    with pytest.raises(ModelRouteDenied):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
        )
    assert client.calls == []


def test_unknown_provider_is_denied_without_execution():
    router = ModelRouter(
        policy=ModelAccessPolicy(allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)})),
        providers={},
    )
    with pytest.raises(ModelRouteDenied, match="not registered"):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
        )


def test_provider_timeout_emits_failure_telemetry_without_sensitive_data():
    events = []
    telemetry = ModelTelemetry(events.append)
    router = make_router(FakeClient(error=TimeoutError("secret prompt must not leak")), telemetry=telemetry)
    with pytest.raises(ProviderExecutionError, match="TimeoutError"):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "private prompt"}],
        )
    assert len(events) == 1
    assert events[0].transport_success is False
    assert events[0].operation_success is False
    assert events[0].error_type == "TimeoutError"
    assert "private prompt" not in repr(events[0])


@pytest.mark.parametrize("response", [
    None,
    SimpleNamespace(choices=[]),
    SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None), finish_reason="stop")]),
    SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="x"), finish_reason="length")]),
    SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="x"), finish_reason="stop")], status="incomplete"),
    SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="x" * 20), finish_reason="stop")]),
])
def test_malformed_or_incomplete_response_fails_validation(response):
    client = FakeClient(response=response)
    router = make_router(client)
    provider = router._providers["perplexity"]
    provider._max_output_chars = 10
    with pytest.raises(ResponseValidationError):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
        )


def test_transport_success_and_operation_success_are_recorded_separately():
    events = []
    router = make_router(FakeClient(response=SimpleNamespace(choices=[])), telemetry=ModelTelemetry(events.append))
    with pytest.raises(ResponseValidationError):
        router.complete(
            provider="perplexity", model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "x"}],
        )
    assert events[0].transport_success is True
    assert events[0].operation_success is False


def test_provider_requires_api_key_without_injected_client(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    with pytest.raises(ValueError, match=API_KEY_ENV):
        PerplexityOrchestratorProvider()


def test_provider_default_endpoint_is_preserved():
    assert DEFAULT_BASE_URL == "https://api.perplexity.ai/orchestrator/v1"
