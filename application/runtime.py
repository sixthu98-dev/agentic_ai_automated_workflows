"""Minimal application processing path wired to protocol and batch SLO contracts."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from time import perf_counter_ns
from typing import Any

from quality_assurance.evaluation_slo import (
    BatchMetrics,
    BatchSLOPolicy,
    BatchSLOResult,
    evaluate_batch_slo,
)
from quality_assurance.protocol_contract import validate_protocol_message

MessageHandler = Callable[[Mapping[str, Any]], Any]
Clock = Callable[[], int]


@dataclass(frozen=True)
class ProcessOutcome:
    """Auditable result for one input message."""

    message_id: str | None
    trace_id: str | None
    accepted: bool
    succeeded: bool
    error_code: str | None = None
    validation_errors: tuple[str, ...] = ()
    result: Any = None


@dataclass(frozen=True)
class BatchExecutionReport:
    """Summary of per-message outcomes, metrics and the SLO result."""

    outcomes: tuple[ProcessOutcome, ...]
    metrics: BatchMetrics
    slo_result: BatchSLOResult


class GovernedMessageProcessor:
    """Validate each envelope before invoking application code."""

    def __init__(self, handler: MessageHandler, clock_ns: Clock = perf_counter_ns):
        if not callable(handler):
            raise TypeError("handler must be callable")
        if not callable(clock_ns):
            raise TypeError("clock_ns must be callable")
        self._handler = handler
        self._clock_ns = clock_ns

    def process_batch(
        self,
        messages: Iterable[Any],
        policy: BatchSLOPolicy,
    ) -> BatchExecutionReport:
        """Reject invalid messages, account for handler failures, then evaluate SLO."""

        items = tuple(messages)
        start_ns = self._clock_ns()
        outcomes: list[ProcessOutcome] = []

        for message in items:
            validation = validate_protocol_message(message)
            message_id = (
                message.get("message_id")
                if isinstance(message, Mapping) and isinstance(message.get("message_id"), str)
                else None
            )
            trace_id = (
                message.get("trace_id")
                if isinstance(message, Mapping) and isinstance(message.get("trace_id"), str)
                else None
            )

            if not validation.valid:
                outcomes.append(
                    ProcessOutcome(
                        message_id=message_id,
                        trace_id=trace_id,
                        accepted=False,
                        succeeded=False,
                        error_code="protocol_validation_failed",
                        validation_errors=validation.errors,
                    )
                )
                continue

            try:
                result = self._handler(message)
            except Exception:
                outcomes.append(
                    ProcessOutcome(
                        message_id=message_id,
                        trace_id=trace_id,
                        accepted=True,
                        succeeded=False,
                        error_code="handler_execution_failed",
                    )
                )
            else:
                outcomes.append(
                    ProcessOutcome(
                        message_id=message_id,
                        trace_id=trace_id,
                        accepted=True,
                        succeeded=True,
                        result=result,
                    )
                )

        duration_ms = (self._clock_ns() - start_ns) / 1_000_000
        succeeded = sum(1 for outcome in outcomes if outcome.succeeded)
        metrics = BatchMetrics(
            total=len(outcomes),
            succeeded=succeeded,
            failed=len(outcomes) - succeeded,
            duration_ms=duration_ms,
        )
        return BatchExecutionReport(
            outcomes=tuple(outcomes),
            metrics=metrics,
            slo_result=evaluate_batch_slo(metrics, policy),
        )
