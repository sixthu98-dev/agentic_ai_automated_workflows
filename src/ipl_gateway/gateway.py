"""Orchestrator-integrated tool boundary with audit and response validation."""

from __future__ import annotations

import json
from typing import Any, Callable, Mapping, Protocol

from .models import AuditEvent, GatewayResult, Outcome, ToolRequest
from .policy import IPLDecisionEngine


class ToolExecutor(Protocol):
    def __call__(self, tool_name: str, payload: Mapping[str, Any]) -> Any: ...


class AuditSink(Protocol):
    def append(self, event: AuditEvent) -> None: ...


class ResponseValidator(Protocol):
    def __call__(self, response: Any) -> bool: ...


class InMemoryAuditSink:
    """Small test/local sink. Production deployments should inject durable storage."""

    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        self.events.append(event)


def json_response_validator(response: Any, max_response_bytes: int = 65_536) -> bool:
    try:
        encoded = json.dumps(
            response,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError):
        return False
    return len(encoded) <= max_response_bytes


class ToolGovernanceGateway:
    """Only invokes an external executor after an ALLOW or MODIFY IPL decision."""

    def __init__(
        self,
        decision_engine: IPLDecisionEngine,
        executor: ToolExecutor,
        audit_sink: AuditSink,
        response_validator: ResponseValidator = json_response_validator,
    ) -> None:
        self._decision_engine = decision_engine
        self._executor = executor
        self._audit_sink = audit_sink
        self._response_validator = response_validator

    def execute(self, request: ToolRequest) -> GatewayResult:
        decision = self._decision_engine.decide(request)
        self._audit_sink.append(
            AuditEvent(
                event_type="tool_authorization_decision",
                request_id=request.request_id,
                outcome=decision.outcome.value,
                details={
                    "subject": request.identity.subject,
                    "tool": request.tool_name,
                    "resource": request.resource,
                    "action": request.action,
                    "reason": decision.reason,
                },
            )
        )

        if decision.outcome in (Outcome.DENY, Outcome.ESCALATE):
            return GatewayResult(
                status=decision.outcome.value,
                request_id=request.request_id,
                decision=decision,
            )

        payload = decision.effective_payload or {}
        try:
            response = self._executor(request.tool_name, payload)
        except Exception as exc:  # boundary converts adapter failures to a result
            self._audit_sink.append(
                AuditEvent(
                    event_type="tool_execution_failed",
                    request_id=request.request_id,
                    outcome="EXECUTION_FAILED",
                    details={"error_type": type(exc).__name__},
                )
            )
            return GatewayResult(
                status="EXECUTION_FAILED",
                request_id=request.request_id,
                decision=decision,
                error=type(exc).__name__,
            )

        if not self._response_validator(response):
            self._audit_sink.append(
                AuditEvent(
                    event_type="tool_response_rejected",
                    request_id=request.request_id,
                    outcome="REJECTED",
                    details={"reason": "response_validation_failed"},
                )
            )
            return GatewayResult(
                status="REJECTED",
                request_id=request.request_id,
                decision=decision,
                error="response_validation_failed",
            )

        self._audit_sink.append(
            AuditEvent(
                event_type="tool_response_validated",
                request_id=request.request_id,
                outcome="SUCCESS",
                details={"response_type": type(response).__name__},
            )
        )
        return GatewayResult(
            status="SUCCESS",
            request_id=request.request_id,
            decision=decision,
            result=response,
        )
