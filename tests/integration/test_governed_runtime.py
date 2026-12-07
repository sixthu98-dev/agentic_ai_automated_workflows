import pytest

from application.runtime import GovernedMessageProcessor
from quality_assurance.evaluation_slo import BatchSLOPolicy


pytestmark = pytest.mark.application_integration


def valid_message(message_id="msg-1", trace_id="trace-1", payload=None):
    return {
        "message_id": message_id,
        "message_type": "task.execute",
        "source": "integration-test",
        "trace_id": trace_id,
        "payload": payload or {"operation": "echo"},
    }


def fixed_clock():
    ticks = iter((1_000_000_000, 1_050_000_000))
    return lambda: next(ticks)


def test_processor_calls_handler_only_after_protocol_validation():
    handled = []
    processor = GovernedMessageProcessor(
        lambda message: handled.append(message["message_id"]) or {"ok": True},
        clock_ns=fixed_clock(),
    )
    invalid = valid_message(message_id="bad")
    del invalid["trace_id"]

    report = processor.process_batch(
        [valid_message(), invalid],
        BatchSLOPolicy(min_success_rate=0.5, max_duration_ms=100),
    )

    assert handled == ["msg-1"]
    assert report.outcomes[0].accepted is True
    assert report.outcomes[0].succeeded is True
    assert report.outcomes[0].result == {"ok": True}
    assert report.outcomes[1].accepted is False
    assert report.outcomes[1].error_code == "protocol_validation_failed"
    assert "missing_required_field:trace_id" in report.outcomes[1].validation_errors
    assert (report.metrics.total, report.metrics.succeeded, report.metrics.failed) == (2, 1, 1)


def test_handler_exception_is_accounted_as_failed_outcome():
    def failing_handler(_message):
        raise RuntimeError("private implementation detail")

    processor = GovernedMessageProcessor(failing_handler, clock_ns=fixed_clock())
    report = processor.process_batch(
        [valid_message()],
        BatchSLOPolicy(min_success_rate=0, max_duration_ms=100),
    )

    outcome = report.outcomes[0]
    assert outcome.accepted is True
    assert outcome.succeeded is False
    assert outcome.error_code == "handler_execution_failed"
    assert outcome.result is None
    assert (report.metrics.total, report.metrics.succeeded, report.metrics.failed) == (1, 0, 1)


def test_batch_duration_is_measured_and_policy_is_applied():
    processor = GovernedMessageProcessor(lambda _message: "done", clock_ns=fixed_clock())
    report = processor.process_batch(
        [valid_message()],
        BatchSLOPolicy(min_success_rate=1.0, max_duration_ms=50),
    )

    assert report.metrics.duration_ms == 50
    assert report.slo_result.passed is True


def test_empty_batch_is_reported_and_fails_closed():
    processor = GovernedMessageProcessor(lambda _message: None, clock_ns=fixed_clock())
    report = processor.process_batch(
        [],
        BatchSLOPolicy(min_success_rate=0, max_duration_ms=100),
    )

    assert report.outcomes == ()
    assert report.metrics.total == 0
    assert report.slo_result.passed is False
    assert report.slo_result.violations == ("batch_empty",)


def test_invalid_handler_configuration_is_rejected():
    with pytest.raises(TypeError):
        GovernedMessageProcessor(None)
