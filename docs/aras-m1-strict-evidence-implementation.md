# M1 Strict Evidence Contract — Implementation Status

**Status:** Structural contract foundation implemented; M1 evidence remains UNVERIFIED.  
**Branch:** feat/aras-m1-m2-conformance-integration-20261215  
**Production approval:** NOT_GRANTED.

## Implemented
- Versioned EvidenceRecord and JUnit binding schemas, including per-gate expected counts (5/4/4).
- Schema tests in tests/test_m1_contract_schemas.py.
- Strict per-gate JUnit/EvidenceRecord structural validator and CLI.
- Positive and negative tests for missing properties, mutable digest, wrong head SHA, shared trace, duplicate testcase, skip, record mismatch, artifact mutation and caller-asserted VERIFIED.
- Governed CI executes schema, existing milestone-evidence and strict per-gate validator tests.

The validator's structural PASS is not a VERIFIED verdict. It rejects producer-supplied VERIFIED and always reports verdict UNVERIFIED. Its artifact checks currently bind the JUnit file listed in each per-gate record; canonicalization and manifest hashes are format-checked, not recomputed.

## Remaining acceptance work
1. Actual M1 producer and 13 real fault-injection cases.
2. Full runtime JSON Schema validation inside the evidence validator.
3. RFC 8785 JCS canonicalization and digest recomputation, plus canonical vectors.
4. Complete SHA256SUMS manifest generation/completeness and manifest digest verification.
5. Independent Plane 3 attestor, trusted identity, key management and detached signature verification.
6. Runtime capture of immutable image digest and CI provenance binding.
7. PostgreSQL transactional-store evidence for the M1 gates.
8. Forensic evidence locking before rerun and preservation/upload of raw failure evidence.
9. Mandatory CI invocation against producer-generated per-gate bundles; currently CI runs validator tests, not real M1 evidence validation.

Do not declare M1 Evidence Contract VERIFIED until all remaining items are implemented and independently evidenced. No ADR approval, merge authorization, release approval or production authorization is implied.
