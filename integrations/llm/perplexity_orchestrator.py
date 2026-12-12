"""OpenAI-SDK-compatible Perplexity provider adapter.

Preserves the Run #58 public constructor and complete() signature. The adapter
now rejects direct calls unless the Orchestrator supplies a valid IPL capability.
"""
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from time import perf_counter
from typing import Any

from integrations.llm.model_telemetry import (
    ModelExecutionTelemetry, ModelTelemetry, ProviderExecutionError, elapsed_ms,
)
from integrations.llm.provider_authorization_guard import require_authorized_provider_call
from integrations.llm.response_validator import (
    ResponseValidationError, validate_chat_completion_response,
)

DEFAULT_BASE_URL = "https://api.perplexity.ai/orchestrator/v1"
DEFAULT_MODEL = "perplexity/glm-5.3"
API_KEY_ENV = "PERPLEXITY_API_KEY"
PROVIDER_ID = "perplexity"


class PerplexityOrchestratorProvider:
    def __init__(
        self, *, api_key: str | None = None, base_url: str = DEFAULT_BASE_URL,
        client: Any | None = None, telemetry: ModelTelemetry | None = None,
        max_output_chars: int = 1_000_000,
    ) -> None:
        if isinstance(max_output_chars, bool) or not isinstance(max_output_chars, int) or max_output_chars <= 0:
            raise ValueError("max_output_chars must be a positive integer")
        if client is None:
            resolved_key = api_key or os.environ.get(API_KEY_ENV)
            if not resolved_key:
                raise ValueError(f"{API_KEY_ENV} must be configured")
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError("The OpenAI Python SDK is required") from exc
            client = OpenAI(api_key=resolved_key, base_url=base_url)
        self._client = client
        self._telemetry = telemetry or ModelTelemetry()
        self._max_output_chars = max_output_chars

    @classmethod
    def from_environment(cls) -> "PerplexityOrchestratorProvider":
        return cls(api_key=os.environ.get(API_KEY_ENV))

    def complete(
        self, *, model: str = DEFAULT_MODEL,
        messages: Sequence[Mapping[str, str]], max_tokens: int = 2048,
    ) -> str:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)) or not messages:
            raise ValueError("messages must be a non-empty sequence")

        require_authorized_provider_call(
            provider=PROVIDER_ID, model=model, messages=messages,
            max_tokens=max_tokens, task_type="chat_completion",
        )
        started = perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=model, max_tokens=max_tokens, messages=list(messages),
            )
        except Exception as exc:
            self._telemetry.emit(ModelExecutionTelemetry(
                provider=PROVIDER_ID, model=model, task_type="chat_completion",
                elapsed_ms=elapsed_ms(started), transport_success=False,
                operation_success=False, error_type=type(exc).__name__,
            ))
            raise ProviderExecutionError(
                f"provider execution failed ({type(exc).__name__})"
            ) from None

        try:
            content = validate_chat_completion_response(
                response, max_output_chars=self._max_output_chars,
            )
        except ResponseValidationError as exc:
            self._telemetry.emit(ModelExecutionTelemetry(
                provider=PROVIDER_ID, model=model, task_type="chat_completion",
                elapsed_ms=elapsed_ms(started), transport_success=True,
                operation_success=False, error_type=type(exc).__name__,
            ))
            raise
        self._telemetry.emit(ModelExecutionTelemetry(
            provider=PROVIDER_ID, model=model, task_type="chat_completion",
            elapsed_ms=elapsed_ms(started), transport_success=True,
            operation_success=True,
        ))
        return content
