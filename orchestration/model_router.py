"""Model routing that requires IPL authorization before provider execution."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from ipl.governance import ModelAccessPolicy


class ModelProvider(Protocol):
    def complete(
        self, *, model: str, messages: Sequence[Mapping[str, str]], max_tokens: int
    ) -> str: ...


class ModelRouteDenied(PermissionError):
    """Raised when IPL does not authorize a model-provider route."""


class ModelRouter:
    def __init__(
        self, *, policy: ModelAccessPolicy, providers: Mapping[str, ModelProvider]
    ) -> None:
        self._policy = policy
        self._providers = dict(providers)

    def complete(
        self,
        *,
        provider: str,
        model: str,
        messages: Sequence[Mapping[str, str]],
        max_tokens: int = 2048,
        task_type: str = "chat_completion",
    ) -> str:
        decision = self._policy.evaluate(
            provider=provider, model=model, task_type=task_type
        )
        if not decision.allowed:
            raise ModelRouteDenied(f"IPL denied model route: {decision.reason}")

        selected_provider = self._providers.get(provider)
        if selected_provider is None:
            raise ModelRouteDenied("IPL-authorized provider is not registered")

        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)) or not messages:
            raise ValueError("messages must be a non-empty sequence")

        return selected_provider.complete(
            model=model, messages=messages, max_tokens=max_tokens
        )
