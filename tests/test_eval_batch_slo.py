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
