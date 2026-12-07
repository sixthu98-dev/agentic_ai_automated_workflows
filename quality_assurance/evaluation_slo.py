"""Fail-closed success-rate and duration evaluation for a completed batch."""

from dataclasses import dataclass
import math
from numbers import Real


@dataclass(frozen=True)
class BatchMetrics:
    """Observed batch counters and wall-clock duration in milliseconds."""

    total: int
    succeeded: int
    failed: int
    duration_ms: Real


@dataclass(frozen=True)
class BatchSLOPolicy:
    """Explicit evaluation thresholds; no repository-wide SLO is assumed."""

    min_success_rate: Real
    max_duration_ms: Real

    def __post_init__(self) -> None:
        if (
            isinstance(self.min_success_rate, bool)
            or not isinstance(self.min_success_rate, Real)
            or not math.isfinite(float(self.min_success_rate))
            or not 0 <= self.min_success_rate <= 1
        ):
            raise ValueError("min_success_rate must be a finite number in [0, 1]")
        if (
            isinstance(self.max_duration_ms, bool)
            or not isinstance(self.max_duration_ms, Real)
            or not math.isfinite(float(self.max_duration_ms))
            or self.max_duration_ms <= 0
        ):
            raise ValueError("max_duration_ms must be a finite number greater than 0")


@dataclass(frozen=True)
class BatchSLOResult:
    """Evaluation result with explicit reasons for every failed batch."""

    passed: bool
    success_rate: float | None
    success_rate_ok: bool
    latency_ok: bool
    violations: tuple[str, ...] = ()


def evaluate_batch_slo(metrics: BatchMetrics, policy: BatchSLOPolicy) -> BatchSLOResult:
    """Evaluate count consistency, minimum success rate and maximum duration.

    Empty, malformed, negative, non-finite or internally inconsistent metrics
    fail closed. A metric exactly on either configured threshold passes.
    """

    violations: list[str] = []
    count_values = {
        "total": metrics.total,
        "succeeded": metrics.succeeded,
        "failed": metrics.failed,
    }
    for field, value in count_values.items():
        if isinstance(value, bool) or not isinstance(value, int):
            violations.append(f"{field}_must_be_non_negative_integer")
        elif value < 0:
            violations.append(f"{field}_must_be_non_negative_integer")

    duration = metrics.duration_ms
    if (
        isinstance(duration, bool)
        or not isinstance(duration, Real)
        or not math.isfinite(float(duration))
        or duration < 0
    ):
        violations.append("duration_ms_must_be_finite_non_negative_number")

    if violations:
        return BatchSLOResult(False, None, False, False, tuple(violations))

    if metrics.total == 0:
        return BatchSLOResult(False, None, False, False, ("batch_empty",))

    if metrics.total != metrics.succeeded + metrics.failed:
        return BatchSLOResult(False, None, False, False, ("count_mismatch",))

    success_rate = metrics.succeeded / metrics.total
    success_rate_ok = success_rate >= policy.min_success_rate
    latency_ok = duration <= policy.max_duration_ms

    if not success_rate_ok:
        violations.append("success_rate_below_minimum")
    if not latency_ok:
        violations.append("duration_exceeds_maximum")

    return BatchSLOResult(
        passed=not violations,
        success_rate=success_rate,
        success_rate_ok=success_rate_ok,
        latency_ok=latency_ok,
        violations=tuple(violations),
    )
