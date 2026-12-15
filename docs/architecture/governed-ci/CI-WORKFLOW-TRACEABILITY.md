# Governed CI — Canonical Workflow Traceability

- **Status:** Architecture documentation draft
- **As-of date:** 2026-12-15
- **Repository:** `sixthu98-dev/agentic_ai_automated_workflows`
- **Canonical chain:** `Workflow → Job → Step → Gate → Test Source → JUnit → Verification Report → Commit SHA`
- **Scope:** Documentation-only mapping. This document does not assert that a workflow run passed, that every artifact was uploaded, or that a test suite constitutes production-runtime acceptance.

## 1. Traceability rules

1. A mapping is valid only when each edge is supported by workflow YAML, runner code, test source, or a produced evidence artifact.
2. Keep workflow snapshots tied to immutable commit SHAs. The current `main` workflow and the historical workflow used by PR #50 are separate versions and must not be merged into one inferred topology.
3. Distinguish **configured** (declared in YAML), **invoked** (runner command or test invocation), **produced** (artifact actually emitted), **uploaded** (Actions artifact evidence), and **verified** (validated content and provenance).
4. A JUnit file existing on disk is not sufficient proof of a passing gate. Validate XML structure, test counts, failures/errors, gate result, and provenance.
5. Bind the verification report to the exact source commit, workflow identity, run identity/attempt, event/ref, and hashes of its evidence inputs.
6. Missing evidence is **UNVERIFIED**, not PASS. Do not infer a failure cause from a run-level `conclusion: failure` if job/step logs are unavailable.
7. Specification-reference contract tests must not be represented as production runtime acceptance.

## 2. Current `main` workflow snapshot

- Workflow file: [`.github/workflows/governed-ci.yml`](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/.github/workflows/governed-ci.yml)
- Inspected `main` commit: `43b0fd729e8ce5bfcc247b21c91252b4f60b7f18`
- Workflow file blob SHA observed during inspection: `f378832c09807e2ea3c9960e4db5feb7378d8490`
- Triggers: pull requests targeting `main`; pushes to `feat/**`, `fix/**`, and `chore/**`; manual `workflow_dispatch`.
- Global permission: `contents: read`.
- Concurrency: workflow/ref scoped; in-progress run cancellation enabled.
- The four jobs have no declared `needs:` dependencies and therefore are eligible to run in parallel.

### 2.1 Current job-to-gate mapping

| Workflow | Job | Step / invocation | Gate or verification | Test source / evidence | JUnit / report |
|---|---|---|---|---|---|
| Governed Engineering Control Loop | `governed-verification-pipeline` | Checkout; Python 3.12; Node 22; install `requirements-ci.txt` | Environment preparation | Workflow YAML | N/A |
| Governed Engineering Control Loop | `governed-verification-pipeline` | Prepare and run M1 strict evidence contract tests | M1 strict evidence contract | M1 contract test suite (workflow-prepared source) | `artifacts/m1-contract-tests/m1-contract-tests.xml` |
| Governed Engineering Control Loop | `governed-verification-pipeline` | EV-M1-02 SQLite crash-replay test (`if: always()`) | EV-M1-02 crash-replay evidence | EV-M1-02 test source | `artifacts/m1/EV-M1-02/junit.xml` |
| Governed Engineering Control Loop | `governed-verification-pipeline` | `npm ci`; `python scripts/run_workflow_db_ci.py` | `protocol_message_contract`, `eval_batch_slo`, `node_smoke`; report validation includes `junit_evidence` | `tests/test_protocol_message_contract.py`; `tests/test_eval_batch_slo.py`; Node tests declared in `package.json` | Runner-generated JUnit and `gate-results.json`; `scripts/ci_extra_checks.py` validates required gates and JUnit evidence |
| Governed Engineering Control Loop | `postgresql-force-rls-integration` | PostgreSQL 16 service; create restricted role; apply `migrations/001_claim_check_rls.sql`; run integration suite | PostgreSQL FORCE-RLS integration | `tests/integration/test_claim_check_rls.py`; migration `migrations/001_claim_check_rls.sql` | JUnit and run metadata uploaded by this job; confirm exact path from the workflow/job output before binding a path |
| Governed Engineering Control Loop | `aras-native-runtime-conformance` | PostgreSQL 16 service; install CI + ARAS native requirements; run `scripts/run_aras_native_conformance.py` | ARAS native runtime conformance | `scripts/run_aras_native_conformance.py` and runtime-specific suites | Per-runtime JUnit plus aggregate evidence; confirm exact paths from runner output |
| Governed Engineering Control Loop | `full-regression` | Python 3.12 + Node 22; install CI/runtime/integration dependencies; Docker Compose config/build/smoke; full Python pytest; `npm run test:ci` | Full regression | Python test suite; Node tests in `package.json`; Docker Compose configuration | Full-regression JUnit/evidence upload; confirm exact paths from job output |

### 2.2 Current-main required and supplemental gates

The current `scripts/run_workflow_db_ci.py` declares the following focused gate entries:

| Gate ID | Execution source | Gate role | Evidence validation |
|---|---|---|---|
| `protocol_message_contract` | `tests/test_protocol_message_contract.py` | Required focused contract gate | JUnit validity + gate result |
| `eval_batch_slo` | `tests/test_eval_batch_slo.py` | Required focused evaluation/SLO gate | JUnit validity + gate result |
| `node_smoke` | `npm run test:ci` | Supplemental execution gate | Node command status |
| `junit_evidence` | `scripts/ci_extra_checks.py` | Required evidence-integrity gate | Non-empty, parseable JUnit XML; at least one test; zero failures/errors; required gate statuses PASS |

The runner merges the two Python JUnit suites into `pytest.xml`, writes `gate-results.json`, and invokes `scripts/ci_extra_checks.py`. The validator requires the two Python gates and JUnit evidence to pass; Node smoke is supplemental in classification but must also pass before evidence completion is accepted.

### 2.3 Current-main source references

- [Workflow YAML](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/.github/workflows/governed-ci.yml)
- [Workflow DB CI runner](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/scripts/run_workflow_db_ci.py)
- [Extra evidence checks](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/scripts/ci_extra_checks.py)
- [Protocol message contract tests](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/tests/test_protocol_message_contract.py)
- [Evaluation batch SLO tests](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/tests/test_eval_batch_slo.py)
- [PostgreSQL RLS integration tests](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/tests/integration/test_claim_check_rls.py)
- [ARAS conformance runner](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/43b0fd729e8ce5bfcc247b21c91252b4f60b7f18/scripts/run_aras_native_conformance.py)

## 3. Historical PR #50 workflow snapshot — do not conflate with current `main`

PR #50 (`docs: align Perplexity provider traceability`) ran against this immutable head:

- PR: [#50](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/pull/50)
- Head branch: `curly-broccoli`
- Head SHA: `41d52902c58aa664e819716967f1d4b1a1312b21`
- Merge commit: `820e7b96df214585dba119a65ebd3b3b8ebe8c2c`
- Historical workflow: [`.github/workflows/governed-ci.yml`](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/.github/workflows/governed-ci.yml)

At that SHA, the workflow declared three jobs: `governed-verification-pipeline`, `full-regression`, and `gate1-specification-contracts`.

### 3.1 Historical focused gate chain

| Workflow | Job | Step / invocation | Gate | Test source | JUnit |
|---|---|---|---|---|---|
| Historical PR #50 workflow | `governed-verification-pipeline` | `python scripts/run_workflow_db_ci.py` | `protocol_message_contract` | `tests/test_protocol_message_contract.py` | `protocol-message-contract.xml` |
| Historical PR #50 workflow | `governed-verification-pipeline` | Same runner | `eval_batch_slo` | `tests/test_eval_batch_slo.py` | `eval-batch-slo.xml` |
| Historical PR #50 workflow | `governed-verification-pipeline` | Same runner | `perplexity_provider_adapter` | `tests/test_perplexity_provider_adapter.py` | `perplexity-provider-adapter.xml` |
| Historical PR #50 workflow | `governed-verification-pipeline` | Same runner | `linux_secret_service_github_governance` | `tests/test_linux_secret_service_github_governance.py` | `linux-secret-service-github-governance.xml` |
| Historical PR #50 workflow | `governed-verification-pipeline` | Same runner | `git_credential_helper` | `tests/test_git_credential_helper.py` | `git-credential-helper.xml` |
| Historical PR #50 workflow | `governed-verification-pipeline` | `npm run test:ci` | `node_smoke` | Node test scripts declared in `package.json` | `node-client.xml` (included in evidence contract) |

The historical runner merged the five Python JUnit files into `pytest.xml`, wrote `gate-results.json`, and called `scripts/ci_extra_checks.py`. The evidence validator required all five Python gates and `junit_evidence`; `node_smoke` was supplemental by label but was also required to pass before JUnit evidence could pass.

### 3.2 Historical commit-bound evidence contract

The historical workflow additionally checked that the verification report matched the current Actions context, including source SHA, event, repository, workflow, run ID/attempt, actor, ref, and pull-request metadata where applicable. It required these six gates to be PASS:

- `protocol_message_contract`
- `eval_batch_slo`
- `perplexity_provider_adapter`
- `linux_secret_service_github_governance`
- `git_credential_helper`
- `node_smoke`

It also checked report status, the `gate-results.json` hash binding, and the presence of seven JUnit evidence files:

- `protocol-message-contract.xml`
- `eval-batch-slo.xml`
- `perplexity-provider-adapter.xml`
- `linux-secret-service-github-governance.xml`
- `git-credential-helper.xml`
- `node-client.xml`
- `pytest.xml`

### 3.3 Historical Gate 1 specification contracts

The separate `gate1-specification-contracts` job invoked `scripts/check_gate1_docs.py` and `scripts/run_gate1_contract_checks.py`. The latter ran seven specification-reference suites:

1. `gate1-identity-validation`
2. `gate1-pat-access-restriction`
3. `gate1-pat-lifecycle-governance`
4. `gate1-approval-governance`
5. `gate1-credential-resource-scope`
6. `gate1-execution-boundary`
7. `gate1-evidence-contracts`

Coverage IDs span `TC-G1-01` through `TC-G1-62`. The runner validates missing, unknown, and duplicate coverage IDs and emits per-suite JUnit plus an aggregate report with artifact hashes. Its declared classification is `SPECIFICATION_REFERENCE_CONTRACT_TESTS_NOT_PRODUCTION_RUNTIME_ACCEPTANCE`.

Historical source references:
- [Workflow YAML at PR #50 head](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/.github/workflows/governed-ci.yml)
- [Runner at PR #50 head](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/scripts/run_workflow_db_ci.py)
- [Evidence validator at PR #50 head](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/scripts/ci_extra_checks.py)
- [Gate 1 documentation checker](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/scripts/check_gate1_docs.py)
- [Gate 1 contract runner](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/blob/41d52902c58aa664e819716967f1d4b1a1312b21/scripts/run_gate1_contract_checks.py)

## 4. Version delta: current `main` vs PR #50 head

| Dimension | PR #50 head snapshot | Current `main` snapshot |
|---|---|---|
| Workflow jobs | 3 | 4 |
| Focused provider gate | `perplexity_provider_adapter` present | Not declared in current focused runner |
| Git credential / Linux secret-service focused gates | Present | Not declared in current focused runner |
| Gate 1 specification job | Present | Not declared in current workflow |
| PostgreSQL FORCE-RLS integration job | Not present in that workflow snapshot | Present |
| ARAS native runtime conformance job | Not present in that workflow snapshot | Present |
| Full regression | Present | Present |
| Explicit commit-bound report validation in workflow | Present | Not present in the inspected current YAML |
| Main focused gates | 5 Python gates + Node smoke + JUnit evidence | 2 Python gates + Node smoke + JUnit evidence |

This is a version comparison, not a statement that one workflow is categorically superior. Any restoration, removal, or migration of gates requires a separately reviewed architecture/CI change.

## 5. PR #50 run evidence — known and unknown

- Actions run: [Run #535](https://github.com/sixthu98-dev/agentic_ai_automated_workflows/actions/runs/49504630172)
- Run ID: `49504630172`
- Head SHA: `41d52902c58aa664e819716967f1d4b1a1312b21`
- Event: `pull_request`
- Workflow: `Governed Engineering Control Loop`
- Run status/conclusion: `completed / failure`
- Job endpoint returned zero jobs; artifact endpoint returned no artifacts during inspection.
- **Failure cause:** UNVERIFIED. Do not infer a failing step or gate without job logs or other authoritative evidence.
- **Artifact production/upload:** UNVERIFIED for this run because no artifacts were returned by the inspected endpoint.

## 6. Canonical evidence record

For each gate execution, record one row (or structured record) with these fields:

| Field | Required meaning |
|---|---|
| `workflow_id`, `workflow_path`, `workflow_ref` | Exact workflow identity and immutable source version |
| `run_id`, `run_attempt`, `event`, `ref` | Actions execution identity |
| `repository`, `commit_sha`, `pr_number`, `pr_head_sha`, `pr_base_sha` | Source and review context; PR fields nullable only for non-PR events |
| `job_id`, `job_name`, `step_name` | Exact workflow execution location |
| `gate_id`, `gate_status`, `command` | Gate contract and actual invocation/result |
| `test_source_paths`, `test_source_sha256` | Test implementation identity |
| `junit_path`, `junit_sha256`, `tests`, `failures`, `errors`, `skipped` | Test evidence identity and summary |
| `verification_report_path`, `verification_report_sha256` | Final report identity |
| `gate_results_sha256`, `artifact_bundle_id` | Evidence-input binding and uploaded bundle identity |
| `verification_status` | `PASS`, `FAIL`, or `UNVERIFIED`; missing evidence must not become PASS |

### 6.1 Acceptance invariants

- Every `PASS` gate must resolve to a workflow job/step, a declared command, a test source, and validated test evidence.
- Every report must bind to the exact commit SHA and Actions run attempt.
- Every evidence hash must be calculated from the exact bytes uploaded or otherwise retained.
- JUnit aggregation must preserve suite/test counts and failure/error information; aggregation must not silently convert failures into success.
- Job-level and workflow-level results must be retained independently.
- A workflow run marked failed with missing job details remains `FAIL / CAUSE_UNVERIFIED`, not a guessed root cause.
- Historical and current workflow versions must remain separately addressable by immutable SHA.

## 7. Recommended next implementation boundary

1. Keep this file as the human-readable architecture/traceability contract.
2. Add a machine-readable mapping (for example, `ci/workflow-traceability.yaml`) only after confirming stable job/step IDs and actual JUnit output paths for each job.
3. Add a validator that checks the mapping against workflow YAML, runner gate declarations, test-source paths, JUnit outputs, and verification-report provenance.
4. Run focused positive and negative tests for missing mappings, stale SHAs, duplicate gate IDs, missing JUnit, invalid XML, failed tests, hash mismatch, and commit/run-context mismatch.
5. Require CI to upload the mapping-validation report as evidence. Do not treat documentation token-presence checks as proof of one-to-one requirement-to-test execution.

**Governance boundary:** This change documents inspected workflow snapshots only. It does not edit workflow YAML, alter branch protection, authorize runtime actions, or claim successful CI execution.
