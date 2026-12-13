"""HTTP application entrypoint for the IPL-governed model orchestrator."""
from __future__ import annotations

import hmac
import json
import os
import urllib.request
from dataclasses import asdict
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from ipl.governance import ModelAccessPolicy
from integrations.http_error_sanitization import add_validation_error_sanitizer
from integrations.llm.model_telemetry import (
    ModelExecutionTelemetry, ModelTelemetry, ProviderExecutionError,
)
from integrations.llm.perplexity_orchestrator import (
    DEFAULT_MODEL, PROVIDER_ID, PerplexityOrchestratorProvider,
)
from integrations.llm.response_validator import ResponseValidationError
from orchestration.model_router import ModelRouteDenied, ModelRouter


class TelemetryHttpSink:
    """Best-effort metadata-only delivery to the independent collector service."""
    def __init__(self, *, endpoint: str, api_key: str, timeout_seconds: float = 2.0) -> None:
        self._endpoint = endpoint.rstrip("/") + "/v1/itgsnp/ingest"
        self._api_key = api_key
        self._timeout = timeout_seconds

    def __call__(self, event: ModelExecutionTelemetry) -> None:
        body = json.dumps(asdict(event), separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            self._endpoint, data=body, method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + self._api_key},
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            if response.status not in (200, 201, 202):
                raise RuntimeError("telemetry collector rejected event")


class CompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=200)
    messages: list[dict[str, str]] = Field(min_length=1, max_length=100)
    max_tokens: StrictInt = Field(default=2048, gt=0, le=32768)
    task_type: str = Field(default="chat_completion", min_length=1, max_length=80)

    @field_validator("provider", "model", "task_type")
    @classmethod
    def reject_blank_strings(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("field must not be blank")
        return value

    @field_validator("messages")
    @classmethod
    def validate_messages(cls, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        for message in messages:
            if set(message) != {"role", "content"}:
                raise ValueError("each message must contain only role and content")
            if not message["role"].strip() or not message["content"]:
                raise ValueError("message role and content must be non-empty")
        return messages


class CompletionResponse(BaseModel):
    provider: str
    model: str
    task_type: str
    content: str


def _configured_router(telemetry: ModelTelemetry) -> tuple[ModelRouter, bool]:
    provider_id = os.getenv("MODEL_PROVIDER", PROVIDER_ID)
    model_name = os.getenv("MODEL_NAME", DEFAULT_MODEL)
    providers = {}
    if os.getenv("PERPLEXITY_API_KEY", ""):
        providers[provider_id] = PerplexityOrchestratorProvider(telemetry=telemetry)
    policy = ModelAccessPolicy(allowed_routes=frozenset({(provider_id, model_name)}))
    return ModelRouter(policy=policy, providers=providers), bool(providers)


def create_app(
    *, router: ModelRouter | None = None, api_key: str | None = None,
    telemetry: ModelTelemetry | None = None,
) -> FastAPI:
    resolved_api_key = api_key if api_key is not None else os.getenv("ORCHESTRATOR_API_KEY", "")
    telemetry_key = os.getenv("TELEMETRY_API_KEY", "")
    collector_url = os.getenv("TELEMETRY_COLLECTOR_URL", "http://telemetry-collector:8001")
    resolved_telemetry = telemetry or ModelTelemetry(
        TelemetryHttpSink(endpoint=collector_url, api_key=telemetry_key)
    )
    if router is None:
        resolved_router, model_configured = _configured_router(resolved_telemetry)
    else:
        resolved_router, model_configured = router, True

    app = FastAPI(title="IPL Orchestrator Runtime", version="1.0.0")
    add_validation_error_sanitizer(app)
    app.state.model_router = resolved_router
    app.state.model_execution_configured = model_configured
    app.state.api_key = resolved_api_key

    def require_api_key(authorization: Annotated[str | None, Header()] = None) -> None:
        expected = app.state.api_key
        if not expected:
            raise HTTPException(status_code=503, detail="orchestrator authentication is not configured")
        scheme, separator, token = (authorization or "").partition(" ")
        if not separator or scheme.lower() != "bearer" or not hmac.compare_digest(token, expected):
            raise HTTPException(status_code=401, detail="invalid bearer credentials")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "orchestrator"}

    @app.get("/readyz")
    def readyz() -> dict[str, object]:
        configured = app.state.model_execution_configured
        return {
            "status": "ready" if configured else "degraded",
            "model_execution_configured": configured,
        }

    @app.post(
        "/v1/models/complete", response_model=CompletionResponse,
        dependencies=[Depends(require_api_key)],
    )
    def complete(request: CompletionRequest) -> CompletionResponse:
        if not app.state.model_execution_configured:
            raise HTTPException(status_code=503, detail="no authorized model provider is configured")
        try:
            content = app.state.model_router.complete(
                provider=request.provider, model=request.model, messages=request.messages,
                max_tokens=request.max_tokens, task_type=request.task_type,
            )
        except ModelRouteDenied:
            raise HTTPException(status_code=403, detail="IPL denied the requested model route") from None
        except (ResponseValidationError, ProviderExecutionError):
            raise HTTPException(status_code=502, detail="model provider execution failed validation") from None
        except ValueError:
            raise HTTPException(status_code=422, detail="model request validation failed") from None
        except Exception:
            raise HTTPException(status_code=502, detail="model provider execution failed") from None
        return CompletionResponse(
            provider=request.provider, model=request.model,
            task_type=request.task_type, content=content,
        )

    return app


app = create_app()
