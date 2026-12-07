from dataclasses import replace

import pytest

from application.runtime import GovernedMessageProcessor
from quality_assurance.evaluation_slo import BatchSLOPolicy
from quality_assurance.system_evaluation import evaluate_system_execution


pytestmark = pytest.mark.system_wide_evaluation


def message(message_id, trace_id, payload=None):
    return {
        "message_id": message_id,
        "message_type": "task.execute",
        "source": "system-evaluation-test",
        "trace_id": trace_id,
        "payload": payload or {"operation": "ok"},
    }


def make_report(min_success_rate=0.3):
    ticks = iter((0, 50_000_000))

    def handler(envelope):
        if envelope["payload"].get("operation") == "raise":
            raise RuntimeError("handler failure")
        return {"accepted": True}

    processor = GovernedMessageProcessor(handler, clock_ns=lambda: next(ticks))
    invalid = message("bad-1", "", {"operation": "not-called"})
    del invalid["trace_id"]
    report = processor.process_batch(
        [
            message("ok-1", "trace-1"),
            invalid,
            message("err-1", "trace-2", {"operation": "raise"}),
        ],
        BatchSLOPolicy(min_success_rate=min_success_rate, max_duration_ms=100),
    )
    return report


def test_system_evaluation_accepts_consistent_end_to_end_batch():
    report = make_report()

    result = evaluate_system_execution(
        report,
        BatchSLOPolicy(min_success_rate=0.3, max_duration_ms=100),
    )

    assert result.passed is True
    assert result.violations == ()
    assert result.slo_result.passed is True
    assert (report.metrics.total, report.metrics.succeeded, report.metrics.failed) == (3, 1, 2)


def test_system_evaluation_rejects_counter_outcome_mismatch():
    report = make_report()
    corrupted = replace(report, metrics=replace(report.metrics, failed=1))

    result = evaluate_system_execution(
        corrupted,
        BatchSLOPolicy(min_success_rate=0.3, max_duration_ms=100),
    )

    assert result.passed is False
    assert "failure_count_does_not_match_outcomes" in result.violations
    assert "count_mismatch" in result.slo_result.violations


def test_system_evaluation_rejects_success_after_protocol_rejection():
    report = make_report()
    rejected = replace(
        report.outcomes[1],
        succeeded=True,
        error_code=None,
        validation_errors=(),
    )
    corrupted = replace(
        report,
        outcomes=(report.outcomes[0], rejected, report.outcomes[2]),
        metrics=replace(report.metrics, succeeded=2, failed=1),
    )

    result = evaluate_system_execution(
        corrupted,
        BatchSLOPolicy(min_success_rate=0.3, max_duration_ms=100),
    )

    assert result.passed is False
    assert "outcome_1_rejected_but_succeeded" in result.violations


def test_system_evaluation_recomputes_stored_slo_result():
    report = make_report()
    corrupted = replace(
        report,
        slo_result=replace(report.slo_result, passed=False),
    )

    result = evaluate_system_execution(
        corrupted,
        BatchSLOPolicy(min_success_rate=0.3, max_duration_ms=100),
    )

    assert result.passed is False
    assert "stored_slo_result_does_not_match_recomputed_result" in result.violations


def test_system_evaluation_enforces_requested_policy():
    report = make_report()

    result = evaluate_system_execution(
        report,
        BatchSLOPolicy(min_success_rate=0.8, max_duration_ms=100),
    )

    assert result.passed is False
    assert "batch_slo_failed" in result.violations
    assert "success_rate_below_minimum" in result.slo_result.violations
