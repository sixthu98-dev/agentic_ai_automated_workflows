"""Provider-neutral contracts for ARAS runtime adapters.

This module deliberately uses only the Python standard library so the enterprise
contract does not inherit a framework's Pydantic model or runtime dependency.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, AsyncIterator, Mapping, Protocol, Sequence


class RunStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    RUNNING = "RUNNING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    WAITING_FOR_INPUT = "WAITING_FOR_INPUT"
    RETRYING = "RETRYING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class GatewayOutcome(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    MODIFY = "MODIFY"
    ESCALATE = "ESCALATE"


@dataclass(frozen=True, slots=True)
class RuntimeRequest:
    tenant_id: str
    principal_id: str
    run_id: str
    workflow_id: str
    workflow_version: str
    idempotency_key: str
    correlation_id: str
    goal: str
    input: Mapping[str, Any]
    policy_context_ref: str
    runtime_profile: str
    traceparent: str | None = None
    context_refs: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        required = (
            "tenant_id", "principal_id", "run_id", "workflow_id",
            "workflow_version", "idempotency_key", "correlation_id",
            "goal", "policy_context_ref", "runtime_profile",
        )
        for name in required:
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty trusted string")
        if not isinstance(self.input, Mapping):
            raise TypeError("input must be a mapping")
        if self.traceparent is not None and not _valid_traceparent(self.traceparent):
            raise ValueError("traceparent is not a valid W3C traceparent")
        if any(not isinstance(k, str) or not isinstance(v, str) for k, v in self.metadata.items()):
            raise TypeError("metadata must contain string keys and values")


def _valid_traceparent(value: str) -> bool:
    match = re.fullmatch(r"([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})", value)
    if not match:
        return False
    version, trace_id, parent_id, _flags = match.groups()
    return version != "ff" and int(version, 16) <= 0xfe and trace_id != "0" * 32 and parent_id != "0" * 16


@dataclass(frozen=True, slots=True)
class RunHandle:
    tenant_id: str
    run_id: str
    status: RunStatus
    state_version: int
    checkpoint_ref: str | None = None
    duplicate: bool = False


@dataclass(frozen=True, slots=True)
class RunOutcome:
    tenant_id: str
    run_id: str
    status: RunStatus
    state_version: int
    output_ref: str | None = None
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    schema_version: str
    event_id: str
    event_type: str
    tenant_id: str
    run_id: str
    workflow_id: str
    workflow_version: str
    sequence_no: int
    occurred_at: str
    correlation_id: str
    actor_ref: str
    source_runtime: str
    source_runtime_version: str
    state_version: int
    payload: Mapping[str, Any] = field(default_factory=dict)
    traceparent: str | None = None
    evidence_refs: tuple[str, ...] = ()
    payload_ref: str | None = None

    @classmethod
    def create(
        cls, *, event_type: str, request: RuntimeRequest, runtime: str,
        runtime_version: str, sequence_no: int, state_version: int,
        payload: Mapping[str, Any] | None = None,
    ) -> "RuntimeEvent":
        return cls(
            schema_version="1.0",
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            tenant_id=request.tenant_id,
            run_id=request.run_id,
            workflow_id=request.workflow_id,
            workflow_version=request.workflow_version,
            sequence_no=sequence_no,
            occurred_at=datetime.now(timezone.utc).isoformat(),
            correlation_id=request.correlation_id,
            traceparent=request.traceparent,
            actor_ref=request.principal_id,
            source_runtime=runtime,
            source_runtime_version=runtime_version,
            state_version=state_version,
            evidence_refs=request.evidence_refs,
            payload=dict(payload or {}),
        )


@dataclass(frozen=True, slots=True)
class ToolIntent:
    tenant_id: str
    run_id: str
    principal_id: str
    tool_name: str
    resource_scope: Mapping[str, str]
    arguments: Mapping[str, Any]
    arguments_sha256: str
    effect_key: str
    policy_context_ref: str
    correlation_id: str
    traceparent: str | None = None
    approval_ref: str | None = None


@dataclass(frozen=True, slots=True)
class GatewayDecision:
    outcome: GatewayOutcome
    policy_version: str
    decision_ref: str
    modified_arguments: Mapping[str, Any] | None = None
    reason_code: str | None = None


@dataclass(frozen=True, slots=True)
class ToolExecutionResult:
    decision: GatewayOutcome
    executed: bool
    receipt_ref: str | None = None
    result: Mapping[str, Any] | None = None
    resume_token: str | None = None
    duplicate: bool = False


class RuntimeAdapter(Protocol):
    """Stable application-facing lifecycle contract; framework APIs stay behind it."""

    async def submit(self, request: RuntimeRequest) -> RunHandle: ...

    def stream(
        self, tenant_id: str, run_id: str, cursor: int | None = None
    ) -> AsyncIterator[RuntimeEvent]: ...

    async def resume(
        self, tenant_id: str, run_id: str, resume_token: str,
        resolution: Mapping[str, Any],
    ) -> RunHandle: ...

    async def cancel(self, tenant_id: str, run_id: str, reason: str) -> RunOutcome: ...

    async def get_status(self, tenant_id: str, run_id: str) -> RunOutcome: ...

    async def get_checkpoint_ref(self, tenant_id: str, run_id: str) -> str | None: ...
