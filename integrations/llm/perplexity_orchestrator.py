"""OpenAI-SDK-compatible Perplexity Orchestrator provider adapter.

Call this adapter through orchestration.ModelRouter so IPL policy is evaluated
before the external provider is invoked.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import Any

DEFAULT_BASE_URL = "https://api.perplexity.ai/orchestrator/v1"
DEFAULT_MODEL = "perplexity/glm-5.3"
API_KEY_ENV = "PERPLEXITY_API_KEY"


class PerplexityOrchestratorProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        client: Any | None = None,
        http_client: Any | None = None,
        max_retries: int = 2,
    ) -> None:
        if client is None:
            resolved_key = api_key or os.environ.get(API_KEY_ENV)
            if not resolved_key:
                raise ValueError(f"{API_KEY_ENV} must be configured")
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError(
                    "The OpenAI Python SDK is required; install it with pip install openai"
                ) from exc
            client = OpenAI(
                api_key=resolved_key,
                base_url=base_url,
                http_client=http_client,
                max_retries=max_retries,
            )
        self._client = client

    @classmethod
    def from_environment(cls) -> "PerplexityOrchestratorProvider":
        return cls(api_key=os.environ.get(API_KEY_ENV))

    def close(self) -> None:
        """Close the underlying SDK client and its HTTP transport."""
        close = getattr(self._client, "close", None)
        if callable(close):
            close()

    def complete(
        self,
        *,
        model: str = DEFAULT_MODEL,
        messages: Sequence[Mapping[str, str]],
        max_tokens: int = 2048,
    ) -> str:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)) or not messages:
            raise ValueError("messages must be a non-empty sequence")

        response = self._client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=list(messages),
        )
        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise RuntimeError("Perplexity response did not match the chat-completions contract") from exc
        if not isinstance(content, str):
            raise RuntimeError("Perplexity response content must be a string")
        return content
