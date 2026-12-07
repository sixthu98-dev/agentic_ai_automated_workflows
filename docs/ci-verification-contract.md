# Governed CI Verification Contract

## Trigger and scope

- Pull requests targeting `main` run the governed verification pipeline.
- Pushes to `feat/**`, `fix/**`, and `chore/**` branches run the same pipeline.
- Workflow permissions are read-only (`contents: read`).
- CI does not push commits, create releases, deploy, or merge pull requests.

## Required verification gates

The `governed-verification-pipeline` job is fail-closed and enforces exactly three named checks in `scripts/ci_extra_checks.py`:

1. `protocol_message_contract` — protocol envelope fields, schema version, payload type, and registered architecture layers.
2. `eval_batch_slo` — deterministic evaluation-batch success-rate and p95-latency thresholds.
3. `junit_evidence` — both Python and Node JUnit XML files must exist, parse, contain at least one test, and report zero failures/errors.

The report records `extra.total=3`. The pipeline emits:

- `artifacts/test-evidence/pytest.xml`
- `artifacts/test-evidence/node-client.xml`
- `artifacts/test-evidence/verification-report.json`

The workflow uploads the evidence directory even when tests fail. Missing evidence causes the evidence step to fail.

## Local execution

```bash
python -m pip install pytest
npm ci
python scripts/run_workflow_db_ci.py
```

## Governance boundary

All writes are restricted to the implementation feature branch and the GitHub PR workflow is read-only. No direct changes to `main` are part of this implementation.
