"""Small deterministic evaluation-batch SLO contract used by CI."""

from collections.abc import Mapping, Sequence
from math import ceil
from typing import Any


def evaluate_batch(
    records: Sequence[Mapping[str, Any]],
    *,
    minimum_success_rate: float = 0.95,
    maximum_p95_latency_ms: float = 1000.0,
) -> dict[str, Any]:
    """Evaluate success-rate and p95-latency thresholds for a non-empty batch."""
    if not records:
        raise ValueError("evaluation batch must not be empty")
    if not 0 < minimum_success_rate <= 1:
        raise ValueError("minimum_success_rate must be in (0, 1]")
    if maximum_p95_latency_ms <= 0:
        raise ValueError("maximum_p95_latency_ms must be positive")

    latencies: list[float] = []
    successes = 0
    for index, record in enumerate(records):
        if "success" not in record or "latency_ms" not in record:
            raise ValueError(f"record {index} requires success and latency_ms")
        if not isinstance(record["success"], bool):
            raise ValueError(f"record {index} success must be boolean")
        latency = record["latency_ms"]
        if isinstance(latency, bool) or not isinstance(latency, (int, float)) or latency < 0:
            raise ValueError(f"record {index} latency_ms must be a non-negative number")
        successes += int(record["success"])
        latencies.append(float(latency))

    success_rate = successes / len(records)
    ordered = sorted(latencies)
    p95_index = max(0, ceil(0.95 * len(ordered)) - 1)
    p95_latency_ms = ordered[p95_index]
    success_rate_pass = success_rate >= minimum_success_rate
    latency_pass = p95_latency_ms <= maximum_p95_latency_ms

    return {
        "passed": success_rate_pass and latency_pass,
        "record_count": len(records),
        "success_rate": success_rate,
        "p95_latency_ms": p95_latency_ms,
        "thresholds": {
            "minimum_success_rate": minimum_success_rate,
            "maximum_p95_latency_ms": maximum_p95_latency_ms,
        },
        "checks": {
            "success_rate": success_rate_pass,
            "p95_latency": latency_pass,
        },
    }
