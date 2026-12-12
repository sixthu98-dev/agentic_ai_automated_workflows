"""Short-lived, request-bound authorization capabilities for model execution.

This in-process issuer is a prototype enforcement boundary, not a substitute for
verified workload identity or an isolated runtime security boundary.
"""
from __future__ import annotations

import hashlib
import json
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Iterator, Mapping, Sequence

_ISSUER_SEAL = object()
_ACTIVE_GRANT: ContextVar["ModelAuthorizationEvidence | None"] = ContextVar(
    "active_model_authorization", default=None
)
_ACTIVE_POLICY_VERSION: ContextVar[str | None] = ContextVar(
    "active_model_policy_version", default=None
)


class AuthorizationDenied(PermissionError):
    """No valid request-scoped IPL authorization is active."""


@dataclass(frozen=True)
class ModelAuthorizationEvidence:
    subject: str
    provider: str
    model: str
    task_type: str
    request_digest: str
    policy_version: str
    issued_at: float
    expires_at: float
    _seal: object = field(repr=False, compare=False)


def canonical_request_digest(
    *, provider: str, model: str, messages: Sequence[Mapping[str, str]],
    max_tokens: int, task_type: str,
) -> str:
    payload = {
        "provider": provider, "model": model, "messages": list(messages),
        "max_tokens": max_tokens, "task_type": task_type,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class ModelAuthorizationIssuer:
    def __init__(self, *, ttl_seconds: float = 30.0, subject: str = "model-router") -> None:
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)) or ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if not isinstance(subject, str) or not subject.strip():
            raise ValueError("subject must be a non-empty string")
        self._ttl = float(ttl_seconds)
        self._subject = subject

    def issue(
        self, *, provider: str, model: str, task_type: str,
        request_digest: str, policy_version: str,
    ) -> ModelAuthorizationEvidence:
        if not all(isinstance(value, str) and value.strip() for value in (
            provider, model, task_type, request_digest, policy_version,
        )):
            raise ValueError("authorization evidence fields must be non-empty strings")
        now = time.time()
        return ModelAuthorizationEvidence(
            subject=self._subject, provider=provider, model=model, task_type=task_type,
            request_digest=request_digest, policy_version=policy_version,
            issued_at=now, expires_at=now + self._ttl, _seal=_ISSUER_SEAL,
        )


def validate_evidence(
    evidence: ModelAuthorizationEvidence | None, *, provider: str, model: str,
    task_type: str, request_digest: str, policy_version: str,
) -> None:
    if not isinstance(evidence, ModelAuthorizationEvidence) or evidence._seal is not _ISSUER_SEAL:
        raise AuthorizationDenied("missing or untrusted authorization evidence")
    if evidence.expires_at <= time.time():
        raise AuthorizationDenied("authorization evidence expired")
    expected = (provider, model, task_type, request_digest, policy_version)
    actual = (
        evidence.provider, evidence.model, evidence.task_type,
        evidence.request_digest, evidence.policy_version,
    )
    if actual != expected:
        raise AuthorizationDenied("authorization evidence does not match request or policy")


@contextmanager
def authorized_model_execution(
    evidence: ModelAuthorizationEvidence, *, expected_policy_version: str,
) -> Iterator[None]:
    grant_token = _ACTIVE_GRANT.set(evidence)
    policy_token = _ACTIVE_POLICY_VERSION.set(expected_policy_version)
    try:
        yield
    finally:
        _ACTIVE_POLICY_VERSION.reset(policy_token)
        _ACTIVE_GRANT.reset(grant_token)


def active_model_evidence() -> ModelAuthorizationEvidence | None:
    return _ACTIVE_GRANT.get()


def active_model_policy_version() -> str | None:
    return _ACTIVE_POLICY_VERSION.get()
