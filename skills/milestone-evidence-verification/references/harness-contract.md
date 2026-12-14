# Automated Verification Harness Contract — M1 and M2

## 1. Harness boundary and invocation

The harness is a test-only control plane. It must not add business behavior, weaken production gates, or silently replace external dependencies with mocks. The canonical entry point is:

```bash
./verification/run-milestones.sh \
  --milestones M1,M2 \
  --commit "$(git rev-parse HEAD)" \
  --compose all-local,external \
  --seed 20261214 \
  --evidence-dir evidence/$(git rev-parse --short HEAD)
```

The runner must fail non-zero on the first violated invariant, preserve the failing artifacts, and emit a final `gate-decision.json`. Set `TZ=UTC`, disable nondeterministic test ordering, and record the container runtime, compose version, OS/kernel, dependency lockfile hashes, and image digests.

## 2. JUnit XML and EvidenceRecord validator

### 2.1 Required JUnit shape

Accept either a `<testsuite>` root or a `<testsuites>` root, but normalize to one logical report. Every testcase must have a stable fully qualified name and must not contain `skipped` or `error` children. The aggregate counters must agree with observed testcase nodes:

```text
observed_tests = pass + failure + skipped + error
reported_tests = @tests / sum(testsuite/@tests)
reported_failures = @failures / sum(testsuite/@failures)
reported_errors = @errors / sum(testsuite/@errors)
reported_skipped = @skipped / sum(testsuite/@skipped)
```

Reject missing counters, negative counters, counter mismatches, duplicate testcase identities, empty test suites, malformed XML, external entities, and reports whose declared total is zero.

The following properties are mandatory on the suite that owns each testcase (or on the normalized root if the producer only supports root properties):

```xml
<properties>
  <property name="trace_id" value="01H..."/>
  <property name="gate_id" value="EV-M1-01"/>
  <property name="evidence_id" value="EV-M1-01-20261214T...Z"/>
  <property name="head_sha" value="40-hex-git-sha"/>
  <property name="image_digest" value="registry/name@sha256:64-hex"/>
</properties>
```

Reject missing, blank, duplicated, malformed, or conflicting property values. `gate_id` must be one of `EV-M1-01`, `EV-M1-02`, `EV-M1-03`, `EV-M2-01`, `EV-M2-02`, `EV-M2-03`, or `EV-M2-04`. `head_sha` must equal the execution commit; `image_digest` must match the pinned manifest; `trace_id` and `evidence_id` must match the EvidenceRecord and trace-log index.

### 2.2 EvidenceRecord schema

Use JSON Schema draft 2020-12 semantics. A minimal record is:

```json
{
  "schema_version": "1.0",
  "evidence_id": "EV-M1-01-20261214T230000Z",
  "gate_id": "EV-M1-01",
  "trace_id": "01J...",
  "head_sha": "0123456789abcdef0123456789abcdef01234567",
  "image_digest": "registry/app@sha256:0123456789abcdef...",
  "status": "VERIFIED",
  "started_at": "2026-12-14T23:00:00Z",
  "finished_at": "2026-12-14T23:01:00Z",
  "artifacts": [
    {"path":"junit.xml","sha256":"64-hex"},
    {"path":"trace.jsonl","sha256":"64-hex"}
  ],
  "assertions": {"tests": 1, "failures": 0, "errors": 0, "skipped": 0}
}
```

Require UTC RFC 3339 timestamps, enumerated status (`VERIFIED`, `UNVERIFIED`, `BLOCKED`), unique relative artifact paths, lowercase SHA-256 strings, and an assertion count equal to the normalized JUnit report. The validator must recompute every artifact hash and reject path traversal, absolute paths, symlinks, missing artifacts, and undeclared artifacts included in the bundle.

### 2.3 Validator decision algorithm

1. Parse XML with external entities and network access disabled.
2. Normalize suites and collect properties/counters/testcase results.
3. Parse and validate EvidenceRecord.
4. Verify all five trace bindings agree across XML, EvidenceRecord, traces, and run manifest.
5. Recompute `SHA256SUMS`; reject any mismatch or unlisted artifact.
6. Reject any skipped/error/failure or any counter inconsistency.
7. Emit a validator JUnit report and a signed/hashed decision record. Only then may the functional gate be evaluated.

## 3. Deterministic M1 suite

### EV-M1-01 — validator gate proof

Run positive and negative fixtures in separate testcases:

| Case | Mutation | Expected result |
|---|---|---|
| valid | complete XML, matching EvidenceRecord and hashes | `VERIFIED` |
| missing-xml | remove JUnit XML | `BLOCKED` |
| malformed-xml | truncate XML or inject invalid nesting | `BLOCKED` |
| missing-property | remove any required trace property | `BLOCKED` |
| counter-mismatch | alter `tests`/`errors` counters | `BLOCKED` |
| skipped | add a skipped testcase | `BLOCKED` |
| errored | add an error testcase | `BLOCKED` |
| hash-mismatch | alter artifact after `SHA256SUMS` creation | `BLOCKED` |
| evidence-mismatch | change `trace_id`, `gate_id`, `head_sha`, or digest in one record | `BLOCKED` |

Assert that the CI job exits non-zero for every negative fixture and that no negative fixture can produce a `VERIFIED` decision.

### EV-M1-02 — SIGKILL crash/replay proof

Use a unique `run_id` and deterministic payload. Place a kill hook immediately after each durable stage boundary and terminate the worker with `SIGKILL`; do not gracefully drain it. Required replay points:

```text
SNAPSHOT_VERIFIED → KNOWLEDGE_PROCESSED → IPL_APPROVED
```

For each kill point, restart the worker with the same `run_id` and event ID. Assert:

- the stage receipt is committed exactly once per `(run_id, stage_key)`;
- the transactional outbox event is not duplicated;
- replay resumes from the last committed stage;
- `audit_records` contains one decision per logical transition and correlated `trace_id`;
- `knowledge_records` has one durable row for the logical publication;
- external side effects use an idempotency key and occur once;
- final state is `IPL_APPROVED` and the run is `VERIFIED`.

Use SQL assertions such as:

```sql
SELECT stage_key, COUNT(*)
FROM stage_receipts WHERE run_id = :run_id
GROUP BY stage_key HAVING COUNT(*) <> 1;

SELECT COUNT(*) FROM knowledge_records WHERE run_id = :run_id;
SELECT COUNT(*) FROM audit_records WHERE run_id = :run_id AND trace_id = :trace_id;
```

The query result must be zero duplicate violations, exactly one knowledge record, and the expected count of audit decisions.

### EV-M1-03 — canonical bytes and MAC integrity proof

Generate a payload with semantically equivalent but byte-different JSON forms. Canonicalize with RFC 8785 JCS and sign/MAC only the canonical UTF-8 bytes. Test:

1. reorder object keys in the noncanonical input — canonical bytes and MAC remain stable;
2. change a value, Unicode escape, number representation, or array order — canonical bytes change and verification returns `INTEGRITY_FAILED`;
3. alter the declared SHA-256 — reject before business processing;
4. alter the HMAC/KMS MAC — reject with `INTEGRITY_FAILED`;
5. send a signature for noncanonical bytes while declaring canonical bytes — reject;
6. attempt to export or log KMS key material — fail the harness and redact secrets.

Record canonical bytes (or their safe digest), canonical SHA-256, MAC algorithm/key reference, verification result, and gate decision without recording secret key material.

## 4. End-to-end M2 suite

### EV-M2-01 — all-local profile

Run `docker compose -f docker-compose.yml up --abort-on-container-exit --exit-code-from verification`. Provision isolated PostgreSQL, MinIO/S3-compatible storage, local KMS/MAC fixture, MCP fixture, and A2A fixture. Submit one ingress request at stage A and follow the correlated A→P path without manual intervention. Assert:

- every stage receipt is present once and ordered correctly;
- `knowledge_records` contains the durable final record;
- audit rows and OpenTelemetry spans share the same `trace_id`;
- object persistence and MAC verification succeed;
- the JUnit/EvidenceRecord validator passes;
- the compose command exits zero and produces an immutable evidence bundle.

### EV-M2-02 — external profile

Run `docker compose -f docker-compose.external.yaml up --abort-on-container-exit --exit-code-from verification` with credentials injected only through the approved runtime secret mechanism. Assert:

- AWS S3 `HeadBucket` succeeds and the expected object is persisted;
- AWS KMS `GenerateMac` and `VerifyMac` succeed using a key reference, never exported key material;
- IAM/tenant boundary and TLS/hostname verification are enabled;
- the same A→P state and trace assertions as EV-M2-01 pass;
- captured logs contain no secret values and the external evidence is bound to image digests.

### EV-M2-03 — Tool Governance Gateway boundary proof

Use registered and unregistered tools plus authorized and unauthorized tenants. Assert pre-call DENY for unregistered tool, invalid tool version, missing policy/evidence, unauthorized tenant, invalid input schema, and invalid request MAC. Assert post-call DENY for a response violating `outputSchema`, response MAC, trace binding, or policy constraints. Also include one valid ALLOW for each boundary to prove the harness is not fail-closed by outage.

For every DENY, assert the downstream tool was not invoked for pre-call cases, the response was not released for post-call cases, the reason code is stable, and the decision is present in the signed gate trace.

### EV-M2-04 — honest OSI probe proof

Call `POST /api/v1/connectivity/probe` against a fixture where L1/L2 cannot be probed by the application. Assert exactly:

```json
{
  "l1": {"status":"NOT_PROBED"},
  "l2": {"status":"NOT_PROBED"},
  "l3": {"status":"VERIFIED", "checks":["dns"]},
  "l4": {"status":"VERIFIED", "checks":["tcp"]},
  "l5": {"status":"VERIFIED"},
  "l6": {"status":"VERIFIED"},
  "l7": {"status":"VERIFIED", "checks":["protocol"]}
}
```

Reject fabricated `PASS`/`VERIFIED` for L1 or L2, missing statuses, impossible claims, or a 200 response that hides a probe error. Correlate the probe result with `trace_id` and preserve request/response evidence with secrets removed.

## 5. Bundle layout and promotion gate

```text
evidence/<commit>/
  manifest.json
  gate-decision.json
  junit/EV-M1-01.xml ... EV-M2-04.xml
  records/EV-M1-01.json ... EV-M2-04.json
  traces/*.jsonl
  sql/*.sql
  http/*.json
  compose/*.log
  environment.json
  SHA256SUMS
```

`manifest.json` must list commit, image digests, profile, seed, timestamps, tool versions, and all artifact hashes. Generate `SHA256SUMS` only after redaction and finalization; then verify it in a clean read-only pass. Any post-hash modification invalidates the bundle.

Promotion is allowed only when all seven M1/M2 gates are `VERIFIED`, validator counters show zero failures/errors/skips, and both compose profiles pass. Otherwise set:

```text
status = UNVERIFIED
production_authorization = NOT AUTHORIZED
```

The final report must identify the earliest failed gate, invariant, command, and evidence path. Never convert `NOT_PROBED`, `BLOCKED`, or `UNVERIFIED` into a pass through post-processing.
