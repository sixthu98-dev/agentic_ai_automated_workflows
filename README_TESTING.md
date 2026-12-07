# Quality assurance and integration test contracts

This repository includes a small reference application processor so the protocol
and evaluation contracts are exercised through an executable processing path.
The runtime is transport- and storage-neutral: it is not a production API server,
queue consumer, database adapter or deployment implementation.

## Application processing path

`application.runtime.GovernedMessageProcessor` validates each message envelope
before invoking its handler. Invalid messages are rejected without handler
execution. Handler exceptions become explicit failed outcomes. Every input is
represented in the batch counters, and the resulting metrics are evaluated
against a caller-supplied SLO policy.

## Protocol message envelope

`validate_protocol_message` requires non-empty string values for
`message_id`, `message_type`, `source` and `trace_id`, plus a mapping-valued
`payload`. Unknown keys are accepted as extension fields. The contract is
intentionally minimal and must be reconciled with the authoritative domain wire
schema before production integration.

## Evaluation batch SLO

`evaluate_batch_slo` checks non-empty batches, valid/non-negative counters,
`total == succeeded + failed`, a configured minimum success rate and a configured
maximum duration in milliseconds. Thresholds are mandatory inputs; no production
SLO value is assumed. Equality at either threshold passes. Malformed or
inconsistent observations fail closed.

## System-wide evaluation

`quality_assurance.system_evaluation.evaluate_system_execution` independently
reconciles outcomes with counters, verifies protocol rejection evidence and
trace correlation for accepted messages, and recomputes the SLO result rather
than trusting the result stored by the processor.

## Test layers

- `protocol_message_contract`: protocol envelope unit tests.
- `eval_batch_slo`: SLO calculator unit tests.
- `application_integration`: real processor-to-contract integration tests.
- `system_wide_evaluation`: cross-layer outcome, counter, trace and SLO checks.
- `junit_evidence`: the complete pytest suite and non-empty JUnit evidence.

## Run tests

    python -m pip install pytest
    python -m pytest -q
    python -m pytest -q -m protocol_message_contract
    python -m pytest -q -m eval_batch_slo
    python -m pytest -q -m application_integration
    python -m pytest -q -m system_wide_evaluation
