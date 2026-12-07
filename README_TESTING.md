# Quality assurance test contracts

This repository currently contains no application runtime or production protocol
schema. The quality_assurance package therefore supplies small, independently
testable reference evaluators rather than claiming to validate an unimplemented
application service.

## Protocol message envelope

validate_protocol_message requires non-empty string values for message_id,
message_type, source and trace_id, plus a mapping-valued payload. Unknown keys
are accepted as extension fields. The contract is intentionally minimal and
should be reconciled with the domain's authoritative wire schema before it is
used as an integration boundary.

## Evaluation batch SLO

evaluate_batch_slo checks non-empty batches, valid/non-negative counters,
total == succeeded + failed, a configured minimum success rate and a configured
maximum duration in milliseconds. Thresholds are mandatory inputs; no production
SLO value is assumed by this repository. Equality at either threshold passes.
Malformed or inconsistent observations fail closed.

## Run tests

    python -m pip install pytest
    python -m pytest -q
    python -m pytest -q -m protocol_message_contract
    python -m pytest -q -m eval_batch_slo
