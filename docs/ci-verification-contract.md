# Governed CI Verification Contract

## Trigger and governance scope

- Pull requests targeting `main` run both verification jobs.
- Pushes to `feat/**`, `fix/**`, and `chore/**` branches run both jobs.
- Workflow permissions are read-only (`contents: read`).
- Third-party actions are pinned to reviewed full commit SHAs rather than movable tags.
- Checkout credentials are not persisted after the checkout action.
- CI does not push commits, create releases, deploy, or merge pull requests.

## Focused governance verification

The `governed-verification-pipeline` job is the fast, fail-closed governance layer. Each Python gate has an independent process exit code and JUnit file:

1. `protocol_message_contract` — protocol envelope, schema, payload and registered-layer validation.
2. `eval_batch_slo` — success-rate and nearest-rank p95 latency evaluation with finite numeric input validation.
3. `perplexity_provider_adapter` — OpenAI-compatible Perplexity adapter contract, IPL route authorization, model-router dispatch, input validation and malformed-response handling.
4. `junit_evidence` — validates all focused Python JUnit files, the Node smoke report and the aggregate Python JUnit report.

The runner removes previous generated evidence before starting. It writes `gate-results.json` after every gate, records each command and exit code, then writes a terminal `COMPLETED` state. The report generator will not mark a gate PASS without a matching successful process exit, expected JUnit path, and valid JUnit evidence. Missing, stale, malformed or failed evidence is fail-closed.

Each `gate-results.json` also records `workflow_context`: whether the run came from GitHub Actions or a local invocation, the triggering event, repository, workflow, run ID and attempt, actor, ref, and commit SHA. Pull-request runs additionally record the PR number, base ref, and head SHA. The verification report copies this context, and its hash of `gate-results.json` binds that provenance to the reported test evidence. GitHub Actions rejects missing or mismatched run/PR context before artifacts are uploaded.

The report records `extra.total=4`. Node execution remains a supplemental `node_smoke` check and is included in `junit_evidence`.

Artifacts:

- `artifacts/test-evidence/protocol-message-contract.xml`
- `artifacts/test-evidence/eval-batch-slo.xml`
- `artifacts/test-evidence/perplexity-provider-adapter.xml`
- `artifacts/test-evidence/pytest.xml` (aggregate Python JUnit)
- `artifacts/test-evidence/node-client.xml`
- `artifacts/test-evidence/gate-results.json`
- `artifacts/test-evidence/verification-report.json`

## Node test scope

There is no Node protocol-client implementation in this repository at present. The Node tests are explicitly **JSON envelope serialization smoke tests** only. They do not claim to prove protocol conformance or exercise a production Node client. The Python contract tests remain the implementation-level protocol validation.

## Full regression verification

The independent `full-regression` job runs complete repository Python test discovery and the Node smoke suite. It publishes a separate `full-regression-evidence` artifact.

## Locked Python test dependencies

Install exact CI test dependency versions with:

```bash
python -m pip install --requirement requirements-ci.txt
npm ci
python scripts/run_workflow_db_ci.py
```

The OpenAI Python SDK is a runtime dependency for constructing the live provider client; the adapter imports it lazily. Unit tests inject a compatible fake client and do not require network access or API credentials. Install it in the runtime environment with `python -m pip install openai`.

## Validation and control boundaries

- Layer values must be non-empty strings before allowlist membership is evaluated.
- SLO thresholds and latency observations must be finite numeric values; booleans are not accepted as numbers.
- Model provider/model pairs must be explicitly allowlisted by IPL before dispatch.
- Unknown or unregistered model routes are denied; provider calls do not occur on denied routes.
- API credentials are read from `PERPLEXITY_API_KEY`; never commit credentials or log secret values.
- Missing gate attestations never default to PASS.
- CI remains read-only; it does not merge, deploy, or release.
