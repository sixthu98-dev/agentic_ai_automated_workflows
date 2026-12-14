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
