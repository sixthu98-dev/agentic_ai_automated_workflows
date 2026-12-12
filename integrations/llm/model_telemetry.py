"""Cross-cutting provider telemetry; records metadata only, never prompts or secrets."""
from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Callable


@dataclass(frozen=True)
class ModelExecutionTelemetry:
    provider: str
    model: str
    task_type: str
    elapsed_ms: float
    transport_success: bool
    operation_success: bool
    error_type: str | None = None


class ModelTelemetry:
    def __init__(self, sink: Callable[[ModelExecutionTelemetry], None] | None = None) -> None:
        self._sink = sink

    def emit(self, event: ModelExecutionTelemetry) -> None:
        if self._sink is None:
            return
        try:
            self._sink(event)
        except Exception:
            # Telemetry is evidence, not a control authority or provider dependency.
            return


class ProviderExecutionError(RuntimeError):
    """Sanitized provider failure; does not include request or response content."""


def elapsed_ms(start: float) -> float:
    return round((perf_counter() - start) * 1000.0, 3)
