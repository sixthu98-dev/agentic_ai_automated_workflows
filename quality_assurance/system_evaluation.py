"""Cross-layer evaluation for the reference message-processing runtime."""

from dataclasses import dataclass

from application.runtime import BatchExecutionReport
from quality_assurance.evaluation_slo import (
    BatchSLOPolicy,
    BatchSLOResult,
    evaluate_batch_slo,
)


@dataclass(frozen=True)
class SystemEvaluationResult:
    """System-wide invariant and SLO evaluation result."""

    passed: bool
    violations: tuple[str, ...]
    slo_result: BatchSLOResult


def evaluate_system_execution(
    report: BatchExecutionReport,
    policy: BatchSLOPolicy,
) -> SystemEvaluationResult:
    """Reconcile outcomes, counters, trace evidence and recomputed SLO result."""

    violations: list[str] = []
    outcomes = report.outcomes
    metrics = report.metrics

    if metrics.total != len(outcomes):
        violations.append("total_does_not_match_outcome_count")

    observed_succeeded = 0
    observed_failed = 0

    for index, outcome in enumerate(outcomes):
        if not isinstance(outcome.accepted, bool) or not isinstance(outcome.succeeded, bool):
            violations.append(f"outcome_{index}_has_invalid_status_type")
            observed_failed += 1
            continue

        if outcome.succeeded:
            observed_succeeded += 1
            if not outcome.accepted:
                violations.append(f"outcome_{index}_rejected_but_succeeded")
            if outcome.error_code is not None:
                violations.append(f"outcome_{index}_success_has_error_code")
        else:
            observed_failed += 1

        if outcome.accepted:
            if not isinstance(outcome.trace_id, str) or not outcome.trace_id.strip():
                violations.append(f"outcome_{index}_accepted_without_trace_id")
            if outcome.validation_errors:
                violations.append(f"outcome_{index}_accepted_with_validation_errors")
            if not outcome.succeeded and outcome.error_code != "handler_execution_failed":
                violations.append(f"outcome_{index}_accepted_failure_missing_handler_error")
        else:
            if outcome.succeeded:
                violations.append(f"outcome_{index}_rejected_but_succeeded")
            if outcome.error_code != "protocol_validation_failed":
                violations.append(f"outcome_{index}_rejection_missing_protocol_error")
            if not outcome.validation_errors:
                violations.append(f"outcome_{index}_rejection_missing_validation_evidence")

    if metrics.succeeded != observed_succeeded:
        violations.append("success_count_does_not_match_outcomes")
    if metrics.failed != observed_failed:
        violations.append("failure_count_does_not_match_outcomes")

    expected_slo = evaluate_batch_slo(metrics, policy)
    if report.slo_result != expected_slo:
        violations.append("stored_slo_result_does_not_match_recomputed_result")
    if not expected_slo.passed:
        violations.append("batch_slo_failed")

    return SystemEvaluationResult(
        passed=not violations,
        violations=tuple(violations),
        slo_result=expected_slo,
    )
