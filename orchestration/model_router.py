"""IPL-authorized model routing; public Run #58 complete() interface retained."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from ipl.governance import ModelAccessPolicy
from ipl.model_authorization import ModelAuthorizationIssuer, canonical_request_digest
from ipl.model_policy_v2 import TaskAwareModelPolicy
from orchestration.authorized_provider import AuthorizedProviderBoundary


class ModelProvider(Protocol):
    def complete(self, *, model: str, messages: Sequence[Mapping[str, str]], max_tokens: int) -> str: ...


class ModelRouteDenied(PermissionError):
    """Raised when IPL does not authorize a model-provider route."""


class ModelRouter:
    def __init__(
        self, *, policy: ModelAccessPolicy, providers: Mapping[str, ModelProvider],
        task_policy: TaskAwareModelPolicy | None = None,
        authorization_issuer: ModelAuthorizationIssuer | None = None,
    ) -> None:
        self._policy = policy
        self._providers = dict(providers)
        self._task_policy = task_policy or TaskAwareModelPolicy.from_legacy_routes(policy.allowed_routes)
        self._issuer = authorization_issuer or ModelAuthorizationIssuer()
        self._boundary = AuthorizedProviderBoundary()

    def complete(
        self, *, provider: str, model: str, messages: Sequence[Mapping[str, str]],
        max_tokens: int = 2048, task_type: str = "chat_completion",
    ) -> str:
        # IPL decisions precede provider lookup, credential use and external execution.
        decision = self._policy.evaluate(provider=provider, model=model, task_type=task_type)
        if not decision.allowed:
            raise ModelRouteDenied(f"IPL denied model route: {decision.reason}")
        task_decision = self._task_policy.evaluate(
            provider=provider, model=model, task_type=task_type,
        )
        if not task_decision.allowed:
            raise ModelRouteDenied(f"IPL task policy denied model route: {task_decision.reason}")
        selected_provider = self._providers.get(provider)
        if selected_provider is None:
            raise ModelRouteDenied("IPL-authorized provider is not registered")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)) or not messages:
            raise ValueError("messages must be a non-empty sequence")

        digest = canonical_request_digest(
            provider=provider, model=model, messages=messages,
            max_tokens=max_tokens, task_type=task_type,
        )
        evidence = self._issuer.issue(
            provider=provider, model=model, task_type=task_type,
            request_digest=digest, policy_version=self._task_policy.version,
        )
        return self._boundary.execute(
            provider=selected_provider, evidence=evidence, model=model,
            messages=messages, max_tokens=max_tokens,
        )
