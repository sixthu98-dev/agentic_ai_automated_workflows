"""Typed ports and immutable records for governed tool execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol


class AuthorizationOutcome(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    MODIFY = "MODIFY"
    ESCALATE = "ESCALATE"


@dataclass(frozen=True)
class ToolCall:
    execution_id: str
    tenant_id: str
    trace_id: str
    tool_name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class AuthorizationDecision:
    outcome: AuthorizationOutcome
    reason: str
    effective_arguments: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class ExecutionEvent:
    event_id: str
    execution_id: str
    tenant_id: str
    trace_id: str
    tool_name: str
    event_type: str
    outcome: str
    occurred_at: str
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolExecutionResult:
    status: str
    executed: bool
    value: Any = None
    error_code: str | None = None


class ToolAuthorizer(Protocol):
    def authorize(self, call: ToolCall) -> AuthorizationDecision: ...


class ToolExecutor(Protocol):
    def execute(
        self, call: ToolCall, arguments: Mapping[str, Any]
    ) -> Any: ...


class ExecutionEventStore(Protocol):
    def append_event(self, event: ExecutionEvent) -> None: ...

    def list_for_execution(
        self, execution_id: str, tenant_id: str
    ) -> tuple[ExecutionEvent, ...]: ...


class TelemetrySink(Protocol):
    def emit(self, event: ExecutionEvent) -> None: ...


class ToolResultValidator(Protocol):
    def is_valid(self, result: Any) -> bool: ...
