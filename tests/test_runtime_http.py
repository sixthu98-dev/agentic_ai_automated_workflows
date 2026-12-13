from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from ipl.governance import ModelAccessPolicy
from integrations.llm.model_telemetry import ModelTelemetry
from integrations.llm.perplexity_orchestrator import (
    DEFAULT_MODEL, PerplexityOrchestratorProvider,
)
from integrations.telemetry_collector.app import create_app as create_collector_app
from orchestration.model_router import ModelRouter
from orchestration.runtime_app import create_app as create_orchestrator_app


class FakeClient:
    def __init__(self):
        self.calls = []

        def complete(**kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content="runtime response"),
                    finish_reason="stop",
                )],
                status="completed",
                error=None,
                incomplete_details=None,
            )

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=complete))


def build_runtime(tmp_path):
    collector_client = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )

    def deliver(event):
        payload = {
            "provider": event.provider,
            "model": event.model,
            "task_type": event.task_type,
            "elapsed_ms": float(event.elapsed_ms),
            "transport_success": event.transport_success,
            "operation_success": event.operation_success,
            "error_type": event.error_type,
        }
        response = collector_client.post(
            "/v1/itgsnp/ingest", json=payload,
            headers={"Authorization": "Bearer telemetry-secret"},
        )
        assert response.status_code == 202

    telemetry = ModelTelemetry(deliver)
    provider_client = FakeClient()
    provider = PerplexityOrchestratorProvider(client=provider_client, telemetry=telemetry)
    policy = ModelAccessPolicy(allowed_routes=frozenset({("perplexity", DEFAULT_MODEL)}))
    router = ModelRouter(policy=policy, providers={"perplexity": provider})
    orchestrator_client = TestClient(
        create_orchestrator_app(router=router, api_key="orchestrator-secret")
    )
    return orchestrator_client, collector_client, provider_client


def test_end_to_end_orchestrator_to_telemetry_collector(tmp_path):
    orchestrator, collector, provider = build_runtime(tmp_path)
    response = orchestrator.post(
        "/v1/models/complete",
        headers={"Authorization": "Bearer orchestrator-secret"},
        json={
            "provider": "perplexity",
            "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": "test request"}],
            "max_tokens": 64,
        },
    )
    assert response.status_code == 200
    assert response.json()["content"] == "runtime response"
    assert len(provider.calls) == 1

    events = collector.get(
        "/v1/itgsnp/events",
        headers={"Authorization": "Bearer telemetry-secret"},
    )
    assert events.status_code == 200
    assert events.json()["count"] == 1
    event = events.json()["events"][0]
    assert event["provider"] == "perplexity"
    assert event["operation_success"] == 1
    assert "test request" not in str(event)

    restarted_collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    persisted = restarted_collector.get(
        "/v1/itgsnp/events",
        headers={"Authorization": "Bearer telemetry-secret"},
    )
    assert persisted.status_code == 200
    assert persisted.json()["count"] == 1


def test_orchestrator_requires_bearer_authentication(tmp_path):
    orchestrator, _, provider = build_runtime(tmp_path)
    response = orchestrator.post(
        "/v1/models/complete",
        json={
            "provider": "perplexity", "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": "x"}],
        },
    )
    assert response.status_code == 401
    assert provider.calls == []


def test_orchestrator_sanitizes_validation_errors(tmp_path):
    orchestrator, _, _ = build_runtime(tmp_path)
    secret = "sk-live-validation-secret"
    response = orchestrator.post(
        "/v1/models/complete",
        headers={"Authorization": "Bearer orchestrator-secret"},
        json={
            "provider": "perplexity",
            "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": "test request"}],
            "max_tokens": secret,
        },
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "request validation failed"}
    assert secret not in response.text


def test_ipl_denial_is_fail_closed_before_provider_execution(tmp_path):
    orchestrator, _, provider = build_runtime(tmp_path)
    response = orchestrator.post(
        "/v1/models/complete",
        headers={"Authorization": "Bearer orchestrator-secret"},
        json={
            "provider": "unregistered-provider", "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": "x"}],
        },
    )
    assert response.status_code == 403
    assert provider.calls == []


def test_collector_requires_authentication_and_rejects_prompt_fields(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    payload = {
        "provider": "perplexity", "model": DEFAULT_MODEL,
        "task_type": "chat_completion", "elapsed_ms": 1.5,
        "transport_success": True, "operation_success": True,
    }
    assert collector.post("/v1/itgsnp/ingest", json=payload).status_code == 401
    invalid = {**payload, "prompt": "must never be accepted"}
    assert collector.post(
        "/v1/itgsnp/ingest", json=invalid,
        headers={"Authorization": "Bearer telemetry-secret"},
    ).status_code == 422


def test_collector_rejects_free_form_error_text(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    payload = {
        "provider": "perplexity", "model": DEFAULT_MODEL,
        "task_type": "chat_completion", "elapsed_ms": 1.5,
        "transport_success": False, "operation_success": False,
        "error_type": "secret prompt contents",
    }
    assert collector.post(
        "/v1/itgsnp/ingest", json=payload,
        headers={"Authorization": "Bearer telemetry-secret"},
    ).status_code == 422


def test_health_endpoints_are_independent_of_provider_credentials(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    assert collector.get("/healthz").status_code == 200
    orchestrator = TestClient(create_orchestrator_app(api_key="orchestrator-secret"))
    assert orchestrator.get("/healthz").status_code == 200
    readiness = orchestrator.get("/readyz").json()
    assert readiness["status"] == "degraded"
    assert readiness["model_execution_configured"] is False


def test_collector_rejects_boolean_elapsed_time(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    payload = {
        "provider": "perplexity", "model": DEFAULT_MODEL,
        "task_type": "chat_completion", "elapsed_ms": True,
        "transport_success": True, "operation_success": True,
    }
    assert collector.post(
        "/v1/itgsnp/ingest", json=payload,
        headers={"Authorization": "Bearer telemetry-secret"},
    ).status_code == 422



def test_collector_rejects_unapproved_metadata_values(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    payload = {
        "provider": "perplexity", "model": DEFAULT_MODEL,
        "task_type": "chat_completion", "elapsed_ms": 1.5,
        "transport_success": True, "operation_success": True,
    }
    headers = {"Authorization": "Bearer telemetry-secret"}

    invalid_values = [
        ("provider", "sk-live-secret"),
        ("model", "perplexity/sk-live-secret"),
        ("model", "perplexity/model with prompt text"),
        ("task_type", "chat_completion prompt injection"),
        ("model", "another-provider/model-name"),
    ]
    for field, value in invalid_values:
        response = collector.post(
            "/v1/itgsnp/ingest",
            json={**payload, field: value},
            headers=headers,
        )
        assert response.status_code == 422, (field, value, response.text)


def test_collector_sanitizes_validation_errors(tmp_path):
    collector = TestClient(
        create_collector_app(db_path=tmp_path / "events.sqlite3", api_key="telemetry-secret")
    )
    secret = "sk-live-validation-secret"
    response = collector.post(
        "/v1/itgsnp/ingest",
        json={
            "provider": secret,
            "model": DEFAULT_MODEL,
            "task_type": "chat_completion",
            "elapsed_ms": 1.5,
            "transport_success": True,
            "operation_success": True,
        },
        headers={"Authorization": "Bearer telemetry-secret"},
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "request validation failed"}
    assert secret not in response.text


def test_dockerignore_excludes_all_environment_files_except_example():
    dockerignore = (Path(__file__).resolve().parents[1] / ".dockerignore").read_text()
    patterns = set(dockerignore.splitlines())
    assert ".env" in patterns
    assert ".env.*" in patterns
    assert "!.env.example" in patterns
