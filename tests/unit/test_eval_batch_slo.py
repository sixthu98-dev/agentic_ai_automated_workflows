import pytest

from quality_assurance.evaluation_slo import (
    BatchMetrics,
    BatchSLOPolicy,
    evaluate_batch_slo,
)


pytestmark = pytest.mark.eval_batch_slo


@pytest.fixture
def policy():
    # Test policy only: production SLO thresholds must be agreed by the owner.
    return BatchSLOPolicy(min_success_rate=0.95, max_duration_ms=1_000)


def test_passes_when_metrics_meet_both_thresholds(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=100, succeeded=96, failed=4, duration_ms=1_000),
        policy,
    )

    assert result.passed is True
    assert result.success_rate == 0.96
    assert result.success_rate_ok is True
    assert result.latency_ok is True
    assert result.violations == ()


def test_fails_when_success_rate_is_below_minimum(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=100, succeeded=94, failed=6, duration_ms=900),
        policy,
    )

    assert result.passed is False
    assert result.success_rate == 0.94
    assert "success_rate_below_minimum" in result.violations


def test_fails_when_duration_exceeds_maximum(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=10, succeeded=10, failed=0, duration_ms=1_001),
        policy,
    )

    assert result.passed is False
    assert result.latency_ok is False
    assert "duration_exceeds_maximum" in result.violations


def test_accepts_duration_exactly_at_maximum(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=10, succeeded=10, failed=0, duration_ms=1_000),
        policy,
    )

    assert result.passed is True


def test_rejects_empty_batch(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=0, succeeded=0, failed=0, duration_ms=1),
        policy,
    )

    assert result.passed is False
    assert result.success_rate is None
    assert result.violations == ("batch_empty",)


def test_rejects_inconsistent_counters(policy):
    result = evaluate_batch_slo(
        BatchMetrics(total=10, succeeded=8, failed=1, duration_ms=100),
        policy,
    )

    assert result.passed is False
    assert result.violations == ("count_mismatch",)


@pytest.mark.parametrize(
    "metrics",
    [
        BatchMetrics(total=-1, succeeded=0, failed=0, duration_ms=1),
        BatchMetrics(total=1, succeeded=-1, failed=2, duration_ms=1),
        BatchMetrics(total=1, succeeded=1, failed=0, duration_ms=-1),
        BatchMetrics(total=True, succeeded=1, failed=0, duration_ms=1),
        BatchMetrics(total=1, succeeded=1, failed=0, duration_ms=float("inf")),
    ],
)
def test_rejects_invalid_metrics_fail_closed(metrics, policy):
    result = evaluate_batch_slo(metrics, policy)

    assert result.passed is False
    assert result.success_rate is None
    assert result.violations


@pytest.mark.parametrize(
    "minimum, maximum",
    [(-0.01, 100), (1.01, 100), (float("nan"), 100), (0.9, 0), (0.9, float("inf"))],
)
def test_rejects_invalid_policy(minimum, maximum):
    with pytest.raises(ValueError):
        BatchSLOPolicy(min_success_rate=minimum, max_duration_ms=maximum)
