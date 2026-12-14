---
name: milestone-evidence-verification
description: Specify and audit deterministic automated verification harnesses for evidence-driven milestones M1 and M2. Use for JUnit XML and EvidenceRecord validation, crash-replay fault injection, RFC 8785/HMAC integrity tests, all-local and external A-to-P integration runs, Tool Governance Gateway DENY tests, and honest OSI probe evidence.
---

# Milestone Evidence Verification

Use this skill to turn the M1/M2 verification charter into executable, fail-closed test gates and immutable evidence bundles. Do not add business features while these gates are being implemented.

## Operating rules

1. Pin the Git commit (`head_sha`), container image digests, dependency lockfiles, test seed, timezone, and compose profile before execution.
2. Run the validator before interpreting functional test results. A missing, malformed, unsigned, tampered, or invalid report is `UNVERIFIED`/`BLOCKED`, never a pass.
3. Require every JUnit report to bind to one EvidenceRecord through `<properties>` containing exactly the required trace fields: `trace_id`, `gate_id`, `evidence_id`, `head_sha`, and `image_digest`.
4. Treat any skipped or errored assertion as a gate failure. A test that cannot run must be reported as an explicit failed evidence condition.
5. Store results as a content-addressed bundle containing JUnit XML, EvidenceRecord JSON, trace logs, SQL assertions, HTTP captures where applicable, environment manifest, and `SHA256SUMS`; bind the bundle to the exact commit and image digests.
6. Keep M1 deterministic and isolated. For M2 run the same contract against both `docker-compose.yml` and `docker-compose.external.yaml`, with no manual intervention.

## Required execution order

- `EV-M1-01`: validate a known-good report, then prove missing, malformed, hash-mismatched, and tampered reports are blocked.
- `EV-M1-02`: inject a worker `SIGKILL` at each replay boundary and prove transactional recovery with no duplicate side effects.
- `EV-M1-03`: mutate canonical bytes, SHA-256, and HMAC/KMS MAC inputs and prove G1/G2 reject them as `INTEGRITY_FAILED`.
- `EV-M2-01`: execute the complete A→P loop using the all-local compose profile.
- `EV-M2-02`: execute the same loop using the external connector profile and prove AWS S3/KMS behavior without key export.
- `EV-M2-03`: prove Tool Governance Gateway pre-call and post-call DENY behavior.
- `EV-M2-04`: prove L1/L2 are honestly `NOT_PROBED` while verified L3–L7 results are reported.

Read `references/harness-contract.md` for the normative schemas, test vectors, assertions, command shape, and acceptance matrix.

## Exit decision

Return `VERIFIED` only if all required EV-M1 and EV-M2 cases pass, the evidence validator passes with zero skipped/errors, all evidence hashes recompute, all trace bindings agree, and both compose profiles complete. Otherwise return `UNVERIFIED` and `NOT AUTHORIZED FOR PRODUCTION DEPLOYMENT` with the first failed invariant and its evidence path.
