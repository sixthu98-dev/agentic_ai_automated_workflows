# Governed CI Verification Contract

## Trigger and governance scope

- Pull requests targeting `main` run both verification jobs.
- Pushes to `feat/**`, `fix/**`, and `chore/**` branches run both jobs.
- Workflow permissions are read-only (`contents: read`).
- Third-party actions are pinned to reviewed full commit SHAs rather than movable tags.
- Checkout credentials are not persisted after the checkout action.
- CI does not push commits, create releases, deploy, or merge pull requests.

## Reviewed action pins

| Action | Reviewed release | Pinned commit SHA |
|---|---|---|
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | `v7.1.0` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| `actions/setup-node` | `v7.2.0` | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |

## Focused governance verification

The `governed-verification-pipeline` job is the fast, fail-closed governance layer. It runs the Python suites independently so each required Python gate has its own exit code and JUnit file:

1. `protocol_message_contract` — protocol envelope, schema, payload and registered-layer validation.
2. `eval_batch_slo` — success-rate and nearest-rank p95 latency evaluation with finite numeric input validation.
3. `junit_evidence` — validates the two Python gate reports, the Node smoke report and the aggregate Python JUnit report.

The runner removes previous generated evidence before starting. It writes `gate-results.json` after every gate, records each command and exit code, then writes a terminal `COMPLETED` state. The report generator reads these results and will not mark a gate PASS without a matching successful process exit, expected JUnit path, and valid JUnit evidence. Missing, stale, malformed or failed evidence is fail-closed.

The report keeps `extra.total=3`. Node execution is recorded as a supplemental `node_smoke` check and is included in `junit_evidence`.

Artifacts:

- `artifacts/test-evidence/protocol-message-contract.xml`
- `artifacts/test-evidence/eval-batch-slo.xml`
- `artifacts/test-evidence/pytest.xml` (aggregate Python JUnit)
- `artifacts/test-evidence/node-client.xml`
- `artifacts/test-evidence/gate-results.json`
- `artifacts/test-evidence/verification-report.json`

## Node test scope

There is no Node protocol-client implementation in this repository at present. The Node tests are explicitly **JSON envelope serialization smoke tests** only. They verify fixture serialization/shape and a malformed fixture; they do not claim to prove protocol conformance or exercise a production Node client. The Python contract tests remain the implementation-level protocol validation.

## Full regression verification

The independent `full-regression` job runs the complete repository Python test discovery and the Node smoke suite. It publishes a separate `full-regression-evidence` artifact. Keeping this job separate preserves fast, diagnosable governance gates while adding a repository-wide regression signal.

## Locked Python test dependencies

Install the exact CI test dependency versions with:

```bash
python -m pip install --requirement requirements-ci.txt
npm ci
python scripts/run_workflow_db_ci.py
```

The `requirements-ci.txt` file pins pytest and its runtime dependencies. Node package installation remains lockfile-driven with `npm ci`.

## Validation and control boundaries

- Layer values must be non-empty strings before allowlist membership is evaluated.
- SLO thresholds and latency observations must be finite numeric values; booleans are not accepted as numbers.
- Missing gate attestations never default to PASS.
- `main` remains the protected base; implementation commits target only the feature branch.
