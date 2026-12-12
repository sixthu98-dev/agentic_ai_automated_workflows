"""Adapter-side guard preventing direct, ungoverned provider invocation."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from ipl.model_authorization import (
    AuthorizationDenied, active_model_evidence, active_model_policy_version,
    canonical_request_digest, validate_evidence,
)


def require_authorized_provider_call(
    *, provider: str, model: str, messages: Sequence[Mapping[str, str]],
    max_tokens: int, task_type: str = "chat_completion",
) -> None:
    evidence = active_model_evidence()
    policy_version = active_model_policy_version()
    if evidence is None or policy_version is None:
        raise AuthorizationDenied("direct provider invocation is not authorized")
    digest = canonical_request_digest(
        provider=provider, model=model, messages=messages,
        max_tokens=max_tokens, task_type=task_type,
    )
    validate_evidence(
        evidence, provider=provider, model=model, task_type=task_type,
        request_digest=digest, policy_version=policy_version,
    )
