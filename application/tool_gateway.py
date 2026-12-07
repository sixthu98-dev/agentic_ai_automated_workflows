"""Fail-closed governance boundary for external tool execution."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from application.ports import (
    AuthorizationDecision,
    AuthorizationOutcome,
    ExecutionEvent,
    ExecutionEventStore,
    TelemetrySink,
    ToolAuthorizer,
    ToolCall,
    ToolExecutionResult,
    ToolExecutor,
    ToolResultValidator,
)


class AuditPersistenceError(RuntimeError):
    """Required audit persistence failed; inspect execution_attempted before retrying."""

    def __init__(self, execution_id: str, execution_attempted: bool) -> None:
        self.execution_id = execution_id
        self.execution_attempted = execution_attempted
        super().__init__(
            "required audit event could not be persisted; "
            "tool execution is blocked when this occurs before execution, "
            "and the outcome may be indeterminate after an external call"
        )


class ToolResultValidationError(ValueError):
    """Raised when a tool response violates the configured result contract."""


class _DefaultResultValidator:
    def is_valid(self, result: Any) -> bool:
        try:
            json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError):
            return False
        return True


class ToolGovernanceGateway:
    """Authorize, audit, execute, validate and audit a single tool call.

    Audit persistence is mandatory and fail-closed. Telemetry is best-effort: a
    telemetry outage must not trigger a duplicate external side effect.
    """

    def __init__(
        self,
        authorizer: ToolAuthorizer,
        executor: ToolExecutor,
        event_store: ExecutionEventStore,
        telemetry: TelemetrySink | None = None,
        result_validator: ToolResultValidator | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._authorizer = authorizer
        self._executor = executor
        self._event_store = event_store
        self._telemetry = telemetry
        self._result_validator = result_validator or _DefaultResultValidator()
        self._logger = logger or logging.getLogger(__name__)

    def execute(self, call: ToolCall) -> ToolExecutionResult:
        normalized_call, original_arguments_json = self._normalize_call(call)

        try:
            decision = self._authorizer.authorize(normalized_call)
        except Exception:
            self._record_required(normalized_call, "authorization_failed", "DENY", {
                "error_code": "authorization_service_error",
            })
            return ToolExecutionResult(
                status="denied", executed=False,
                error_code="authorization_service_error",
            )

        if (
            not isinstance(decision, AuthorizationDecision)
            or not isinstance(decision.outcome, AuthorizationOutcome)
            or not isinstance(decision.reason, str)
            or not decision.reason.strip()
        ):
            self._record_required(normalized_call, "authorization_failed", "DENY", {
                "error_code": "invalid_authorization_decision",
            })
            return ToolExecutionResult(
                status="denied", executed=False,
                error_code="invalid_authorization_decision",
            )

        event_type = "tool_authorized" if decision.outcome in {
            AuthorizationOutcome.ALLOW, AuthorizationOutcome.MODIFY
        } else "tool_authorization_blocked"
        self._record_required(normalized_call, event_type, decision.outcome.value, {
            "reason": decision.reason[:256],
        })

        if decision.outcome is AuthorizationOutcome.DENY:
            return ToolExecutionResult("denied", executed=False, error_code="tool_denied")
        if decision.outcome is AuthorizationOutcome.ESCALATE:
            return ToolExecutionResult("escalated", executed=False, error_code="approval_required")

        if decision.outcome is AuthorizationOutcome.MODIFY:
            try:
                arguments_json = self._serialize_arguments(decision.effective_arguments)
            except (TypeError, ValueError):
                self._record_required(normalized_call, "tool_execution_blocked", "DENY", {
                    "error_code": "modified_arguments_invalid",
                })
                return ToolExecutionResult(
                    "denied", executed=False, error_code="modified_arguments_invalid"
                )
        else:
            arguments_json = original_arguments_json

        # Decode a fresh copy after authorization so policy-side mutation cannot
        # silently alter the original request that was authorized.
        arguments = json.loads(arguments_json)
        execution_call = ToolCall(
            execution_id=normalized_call.execution_id,
            tenant_id=normalized_call.tenant_id,
            trace_id=normalized_call.trace_id,
            tool_name=normalized_call.tool_name,
            arguments=arguments,
        )

        try:
            value = self._executor.execute(execution_call, arguments)
        except Exception as exc:
            self._record_required(execution_call, "tool_execution_failed", "FAIL", {
                "error_code": "tool_execution_failed",
                "error_type": type(exc).__name__,
            }, execution_attempted=True)
            return ToolExecutionResult(
                "failed", executed=True, error_code="tool_execution_failed"
            )

        try:
            if not self._result_validator.is_valid(value):
                raise ToolResultValidationError("tool result rejected by validator")
            result_json = json.dumps(
                value, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode("utf-8")
        except Exception as exc:
            self._record_required(execution_call, "tool_execution_failed", "FAIL", {
                "error_code": "tool_result_validation_failed",
                "error_type": type(exc).__name__,
            }, execution_attempted=True)
            return ToolExecutionResult(
                "failed", executed=True, error_code="tool_result_validation_failed"
            )

        self._record_required(execution_call, "tool_execution_succeeded", "SUCCESS", {
            "result_sha256": hashlib.sha256(result_json).hexdigest(),
            "result_type": type(value).__name__,
        }, execution_attempted=True)
        return ToolExecutionResult("succeeded", executed=True, value=value)

    @classmethod
    def _normalize_call(cls, call: ToolCall) -> tuple[ToolCall, str]:
        if not isinstance(call, ToolCall):
            raise TypeError("call must be a ToolCall")
        for field_name in ("execution_id", "tenant_id", "trace_id", "tool_name"):
            value = getattr(call, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        arguments_json = cls._serialize_arguments(call.arguments)
        arguments = json.loads(arguments_json)
        return (
            ToolCall(
                execution_id=call.execution_id,
                tenant_id=call.tenant_id,
                trace_id=call.trace_id,
                tool_name=call.tool_name,
                arguments=arguments,
            ),
            arguments_json,
        )

    @staticmethod
    def _serialize_arguments(arguments: Any) -> str:
        if not isinstance(arguments, Mapping):
            raise TypeError("arguments must be an object")
        if any(not isinstance(key, str) or not key for key in arguments):
            raise ValueError("argument keys must be non-empty strings")
        return json.dumps(
            dict(arguments), sort_keys=True, separators=(",", ":"), allow_nan=False
        )

    def _record_required(
        self,
        call: ToolCall,
        event_type: str,
        outcome: str,
        details: Mapping[str, Any],
        execution_attempted: bool = False,
    ) -> None:
        event = ExecutionEvent(
            event_id=str(uuid.uuid4()),
            execution_id=call.execution_id,
            tenant_id=call.tenant_id,
            trace_id=call.trace_id,
            tool_name=call.tool_name,
            event_type=event_type,
            outcome=outcome,
            occurred_at=datetime.now(timezone.utc).isoformat(),
            details=dict(details),
        )
        try:
            self._event_store.append_event(event)
        except Exception as exc:
            raise AuditPersistenceError(call.execution_id, execution_attempted) from exc
        if self._telemetry is not None:
            try:
                self._telemetry.emit(event)
            except Exception:
                self._logger.exception(
                    "telemetry emission failed for execution_id=%s", call.execution_id
                )
