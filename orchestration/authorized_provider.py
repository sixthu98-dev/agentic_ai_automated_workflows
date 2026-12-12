"""Orchestrator-controlled provider dispatch using a scoped IPL capability."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from ipl.model_authorization import (
    ModelAuthorizationEvidence, authorized_model_execution,
)


class AuthorizedProvider(Protocol):
    def complete(self, *, model: str, messages: Sequence[Mapping[str, str]], max_tokens: int) -> str: ...


class AuthorizedProviderBoundary:
    def execute(
        self, *, provider: AuthorizedProvider, evidence: ModelAuthorizationEvidence,
        policy_version: str, model: str, messages: Sequence[Mapping[str, str]],
        max_tokens: int,
    ) -> str:
        with authorized_model_execution(evidence, expected_policy_version=policy_version):
            return provider.complete(model=model, messages=messages, max_tokens=max_tokens)
