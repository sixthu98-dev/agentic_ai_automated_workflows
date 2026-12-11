import pytest

from evaluation.slo import evaluate_batch


def test_eval_batch_slo_passes_at_declared_thresholds():
    records = [
        {"success": index < 19, "latency_ms": 100 + index * 10}
        for index in range(20)
    ]
    result = evaluate_batch(records)
    assert result["passed"] is True
    assert result["success_rate"] == 0.95
    assert result["checks"] == {"success_rate": True, "p95_latency": True}


def test_eval_batch_slo_fails_below_success_rate_threshold():
    records = [
        {"success": index < 18, "latency_ms": 100}
        for index in range(20)
    ]
    result = evaluate_batch(records)
    assert result["passed"] is False
    assert result["checks"]["success_rate"] is False


def test_eval_batch_slo_fails_when_p95_exceeds_limit():
    records = [
        {"success": True, "latency_ms": 1500 if index >= 18 else 100}
        for index in range(20)
    ]
    result = evaluate_batch(records)
    assert result["passed"] is False
    assert result["checks"]["p95_latency"] is False


def test_eval_batch_slo_rejects_empty_batch():
    with pytest.raises(ValueError, match="must not be empty"):
        evaluate_batch([])


@pytest.mark.parametrize(
    "latency", [float("nan"), float("inf"), float("-inf"), True, "100", -1]
)
def test_eval_batch_slo_rejects_invalid_latency_values(latency):
    with pytest.raises(ValueError, match="finite non-negative number"):
        evaluate_batch([{"success": True, "latency_ms": latency}])


@pytest.mark.parametrize(
    ("parameter", "value"),
    [
        ("minimum_success_rate", float("nan")),
        ("minimum_success_rate", float("inf")),
        ("minimum_success_rate", True),
        ("maximum_p95_latency_ms", float("nan")),
        ("maximum_p95_latency_ms", float("inf")),
        ("maximum_p95_latency_ms", False),
    ],
)
def test_eval_batch_slo_rejects_invalid_numeric_thresholds(parameter, value):
    with pytest.raises(ValueError):
        evaluate_batch([{"success": True, "latency_ms": 1}], **{parameter: value})


def test_eval_batch_slo_rejects_non_mapping_record():
    with pytest.raises(ValueError, match="must be a mapping"):
        evaluate_batch([None])
