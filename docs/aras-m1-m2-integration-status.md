# ARAS M1/M2 Conformance Integration Status

**Status:** Partial implementation; release authorization remains blocked  
**Baseline:** main at df047dead03023d0743a60947a7d3e5b89ac3f50  
**Follow-up branch:** feat/aras-m1-m2-conformance-integration-20261215

## 1. Evidence correction

The uploaded native conformance evidence for source SHA
07e6c02048c4c6f550b11dc815a43dd29a43c8f5 records:

| Runtime | Executed | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| LangGraph 1.3.3 | 6 | 6 | 0 | 0 |
| OpenAI Agents SDK 0.27.0 | 6 | 6 | 0 | 0 |
| Google ADK 2.16.1 | 6 | 6 | 0 | 0 |
| **Total** | **18** | **18** | **0** | **0** |

The aggregate report records overall_status=PASS, acceptance_met=true, and
production_approval=NOT_GRANTED. This proves the six native framework scenarios
for that source SHA, not M1/M2 harness acceptance or production readiness.

The supplied JUnit files do not contain the required M1 properties, and no
matching EvidenceRecord was supplied. They cannot be promoted to M1 VERIFIED
evidence by the validator.

## 2. Implemented test-only controls

- verification/milestone_evidence.py validates JUnit counters and testcase
  identities, five trace bindings, EvidenceRecord fields, commit/image binding,
  UTC timestamps, artifact path safety, SHA-256, and zero skip/failure/error.
- verify_canonical_bytes_integrity checks SHA-256 and HMAC-SHA256 over bytes
  already canonicalized by its caller. It does not implement RFC 8785 JCS.
- src/aras_runtime/connectivity.py enforces honest application-level OSI
  reporting: L1/L2 are NOT_PROBED; L3-L7 use the contract-defined statuses.

These are validation helpers, not production services or independent attestations.

## 3. Coverage matrix

| Gate | Status | Remaining proof |
|---|---|---|
| EV-M1-01 JUnit/EvidenceRecord validator | Partial | Strict JCS-bound manifest, SHA256SUMS completeness, independent attestation, CI bundle validation |
| EV-M1-02 SIGKILL crash/replay | Not implemented | Kill/restart worker at all three stage boundaries; exactly-once SQL assertions |
| EV-M1-03 RFC 8785 + SHA-256 + HMAC/KMS | Partial | RFC 8785 implementation, canonical-byte vectors, KMS MAC and tamper-negative tests |
| EV-M2-01 all-local A→P Compose | Not implemented | Dedicated ARAS docker-compose.yml and full correlated A→P evidence |
| EV-M2-02 external A→P Compose | Not implemented | docker-compose.external.yaml, AWS S3/KMS/IAM/TLS evidence |
| EV-M2-03 Gateway pre/post DENY | Partial | Pre-call DENY exists; post-call response denial and response suppression remain |
| EV-M2-04 OSI L1/L2 honesty | Contract helper | Wire validator into a probe endpoint and capture request/response evidence |

The existing repository compose.yaml is the telemetry/orchestrator smoke-test
stack; it is not proof of ARAS M2 all-local or external profiles.

## 4. Blocking governance sequence

1. ADR completion and formal approval.
2. Independent design/conformance review.
3. M1/M2 harness acceptance, including all seven EV gates.
4. Approved tenant-isolated StateRepository and IPL-integrated Gateway deployment evidence.
5. Security E2E evidence.
6. Independent release attestation.
7. Explicit production release authorization.

Native six-scenario conformance does not substitute for these gates.
production_approval remains NOT_GRANTED and production_authorization remains
NOT AUTHORIZED.

## 5. Strict M1 evidence implementation progress

The follow-on implementation adds the following reusable components:

- `scripts/package_m1_gate_evidence.py`: packages one completed, single-suite JUnit report into a gate-specific directory; injects unique trace/evidence bindings; rejects count mismatch, duplicate testcase identity, failures, errors and skips; writes an `UNVERIFIED` EvidenceRecord. It is a packager, not the M1 test executor.
- `scripts/capture_m1_image_provenance.py`: captures the running container's image ID and requires its inspected RepoDigest to match an immutable `image@sha256:...` reference. Mutable tags and missing RepoDigests are rejected.
- `verification/m1_integrity.py`: uses pinned `rfc8785==0.1.4`; calculates the JCS artifact-manifest hash and EvidenceRecord hash. The self-referential `canonical_sha256` field is omitted from the canonical record projection; `manifest_sha256` remains included.
- `scripts/validate_m1_evidence.py`: combines per-gate JUnit/EvidenceRecord checks, Draft 2020-12 schema validation, cross-gate trace/evidence uniqueness, image provenance binding, and JCS/artifact manifest verification.
- `scripts/create_m1_attestation.py` and `scripts/verify_m1_attestation.py`: provide detached Ed25519 Plane 3 signing/verification interfaces. The signer requires an externally provisioned private key and attestor identity; no key is stored in the repository.
- `scripts/lock-sec-e2e-evidence.sh`: copies evidence into a timestamped restricted directory, generates a SHA-256 file manifest, and removes write permissions from the copy.

### Current implementation boundary

These components are building blocks, not completed M1 acceptance:

1. No actual `scripts/m1_fault_injection_suite.py` or equivalent gate executor exists on this branch yet. The packager consumes completed JUnit output and does not manufacture test execution.
2. The image capture utility is not yet wired to a digest-pinned runtime container in governed CI. A caller-supplied digest is not accepted by the packager; a captured provenance JSON is required, but its trust must still be anchored to independently verifiable CI provenance.
3. Plane 3 key provisioning, custody, rotation, signer isolation and trusted attestor execution are not configured. The signer/verifier are not yet a deployed independent attestation plane.
4. The forensic lock helper is not yet wired into the M1 CI failure path or artifact upload sequence.
5. The strict evidence validator and new tests have been added to the governed CI test command, but a post-change GitHub Actions run has not yet been observed for the latest branch head.

Accordingly, no current bundle can be declared `M1 Evidence Contract: VERIFIED` from these implementation changes alone. The packager intentionally emits `verdict=UNVERIFIED`; production approval remains `NOT_GRANTED`.

### CI evidence for this implementation revision

Workflow run 509 completed against head SHA `ac9fb7e0dcdf5ee1b0b7b73cde6510f1b14adcad`:

- Governed verification pipeline: PASS; strict M1 contract JUnit: 39 tests, 0 failures, 0 errors, 0 skips.
- PostgreSQL FORCE RLS integration: PASS.
- Full regression: 140 passed, 19 skipped; Docker Compose smoke test passed.
- Native runtime conformance: LangGraph 6/6, OpenAI Agents SDK 6/6, Google ADK 6/6; aggregate 18/18, zero failures/errors/skips.
- All four workflow jobs: PASS.
- Dedicated M1 JUnit artifact was uploaded separately as `m1-contract-test-evidence-49397717527-1`; it is not overwritten by the downstream governed-verification job.

The native aggregate report binds to the workflow head SHA and continues to record
`production_approval=NOT_GRANTED`. The 39 passing contract tests validate the
implementation components and negative controls; they are not the missing 13
actual M1 fault-injection executions.
