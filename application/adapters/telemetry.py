"""Structured standard-library logging adapter for local telemetry."""

import json
import logging

from application.ports import ExecutionEvent


class LoggingTelemetrySink:
    """Emit event metadata only; tool arguments and result bodies are excluded."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("governed_execution.telemetry")

    def emit(self, event: ExecutionEvent) -> None:
        self._logger.info(
            json.dumps(
                {
                    "event_id": event.event_id,
                    "execution_id": event.execution_id,
                    "tenant_id": event.tenant_id,
                    "trace_id": event.trace_id,
                    "tool_name": event.tool_name,
                    "event_type": event.event_type,
                    "outcome": event.outcome,
                    "occurred_at": event.occurred_at,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
