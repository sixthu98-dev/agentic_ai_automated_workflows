# PostgreSQL FORCE ROW LEVEL SECURITY Verification

**Document ID:** VER-DB-001  
**Version:** 1.1.0  
**Status:** Proposed — pending execution evidence  
**Scope:** Claim-check artifact persistence and tenant isolation  
**Related requirements:** AR-009, AR-010, SEC-001, SEC-002, QA-001

## 1. Objective

Establish verifiable tenant isolation for `claim_check_artifacts` using PostgreSQL
Row-Level Security (RLS), including `ENABLE ROW LEVEL SECURITY` and
`FORCE ROW LEVEL SECURITY`.

This document defines the control objective and test procedure. It does not claim
that the migration or tests have been executed successfully.

## 2. Security invariants

| ID | Invariant | Required result |
|---|---|---|
| RLS-INV-001 | Runtime role is not a superuser | `rolsuper = false` |
| RLS-INV-002 | Runtime role cannot bypass RLS | `rolbypassrls = false` |
| RLS-INV-003 | RLS is enabled | `relrowsecurity = true` |
| RLS-INV-004 | RLS is forced | `relforcerowsecurity = true` |
| RLS-INV-005 | Tenant A reads its own artifact | One matching row |
| RLS-INV-006 | Tenant B cannot read Tenant A's artifact | Zero matching rows |
| RLS-INV-007 | Tenant A cannot insert a Tenant B artifact | RLS policy violation |
| RLS-INV-008 | Tenant B cannot update Tenant A's artifact | Zero affected rows |

## 3. Trust boundary and assumptions

- The migration is applied by an authorized database migration role.
- Tests connect with a dedicated non-superuser, non-`BYPASSRLS` role.
- `DATABASE_URL` points only to a disposable or dedicated integration database.
- Tenant context is set transaction-locally with
  `set_config('app.current_tenant_id', tenant_id, true)`.
- The application must derive tenant identity from authenticated server-side
  context. A caller-controlled tenant identifier is not an authorization source.
- Table grants and credential management remain separate controls; RLS does not
  replace them.

### 3.1 Important limitation of custom tenant settings

A custom PostgreSQL setting such as `app.current_tenant_id` is not, by itself,
a cryptographically trusted identity boundary. A database session able to issue
arbitrary SQL under the application role can generally change its own custom
setting. Therefore this policy protects against omitted tenant predicates and
ordinary application query mistakes, but must not be treated as protection
against arbitrary SQL execution under a compromised application credential.

The application must bind tenant context to authenticated server-side identity,
use parameterized queries, and prevent untrusted callers from issuing arbitrary
SQL. Higher-assurance threat models should evaluate per-tenant database roles
or a separately reviewed trusted-context mechanism. This limitation must be
included in the security review and acceptance decision.

## 4. Setup procedure

Install the isolated integration dependencies:

```bash
python -m pip install -r requirements-integration.txt
```

Apply the migration using the approved migration role:

```bash
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f migrations/001_claim_check_rls.sql
```

Set `DATABASE_URL` to the dedicated test database using the runtime test role.
Do not use a production URL or a superuser connection.

Run the integration test:

```bash
pytest -q -m integration tests/integration/test_claim_check_rls.py
```

If `DATABASE_URL` is absent, the test is skipped. A skipped test is not a
passing security verification.

## 5. Verification method

1. Inspect role flags and relation RLS flags.
2. Set transaction-local tenant context to Tenant A.
3. Insert and read a Tenant A artifact.
4. Attempt a Tenant B insert while Tenant A context is active; require an RLS
   permission error.
5. Switch transaction-local context to Tenant B.
6. Verify Tenant A's artifact is invisible.
7. Attempt to update the invisible artifact; require zero affected rows.
8. Roll back the test transaction and confirm no fixture data remains.

The expected result for an UPDATE filtered by RLS is generally zero affected
rows, not necessarily an exception. INSERT violations are checked against the
policy's `WITH CHECK` expression.

## 6. Acceptance criteria

Verification is **PASS** only when all eight invariants pass against the
migrated database using the required runtime role and the custom-setting trust
limitation has been reviewed and accepted or mitigated.

Verification is **BLOCKED** when prerequisites are missing, including an
unavailable database, missing migration, or unsuitable role.

Verification is **FAIL** when any invariant produces an unexpected result.
A skipped test must be reported as SKIPPED/BLOCKED, never PASS.

## 7. Evidence record

Record the following for each execution:

| Field | Description |
|---|---|
| verification_id | Unique execution identifier |
| repository | Repository full name |
| commit_sha | Exact tested commit |
| migration | Migration filename and checksum |
| database_engine | PostgreSQL version |
| runtime_role | Database role name; never record credentials |
| test_command | Exact command executed |
| test_result | PASS / FAIL / BLOCKED / SKIPPED |
| junit_artifact | JUnit XML artifact reference |
| trace_id | Correlation identifier, when available |
| executed_at | UTC timestamp |

Do not include connection strings, passwords, HMAC keys, or other secrets in
logs or evidence artifacts.

## 8. Architecture traceability

| Requirement | Component | Evidence |
|---|---|---|
| AR-008 | Response Validator | Validated execution result before state mutation |
| AR-009 | State Management / Database | Transaction outcome and RLS verification |
| AR-010 | Audit & Evidence Repository | Immutable audit reference and integrity metadata |
| SEC-001 | PostgreSQL RLS Policy | Cross-tenant read isolation |
| SEC-002 | PostgreSQL RLS Policy | Cross-tenant write rejection |
| QA-001 | Integration Test Suite | JUnit XML and CI execution record |

## 9. Governed CI execution model

The `postgresql-force-rls-integration` job in
`.github/workflows/governed-ci.yml` provisions an isolated PostgreSQL 16
service for each workflow run. It does not connect to a shared or production
database.

The job follows this sequence:

1. Wait for the PostgreSQL service health check.
2. Generate a fresh 256-bit runtime-role password with
   `openssl rand -hex 32`; mask it from Actions logs.
3. Create `claim_check_ci` with `NOSUPERUSER`, `NOBYPASSRLS`,
   `NOCREATEDB`, and `NOCREATEROLE`.
4. Apply the migration using the service's administrative connection.
5. Grant only schema usage and the table DML privileges required by the test.
6. Export the runtime-only `DATABASE_URL` to the job environment and run the
   integration test as `claim_check_ci`.
7. Upload the JUnit XML, PostgreSQL server version, migration SHA-256, and
   run metadata as a 14-day Actions artifact.

The service administrator password is a test-only value scoped to the
disposable service container. It is not a repository secret and must never be
reused outside this job. The generated runtime password is not committed,
printed, or included in evidence artifacts. The runtime URL is available only
to subsequent steps in this job. The job has read-only repository permissions.

Artifact name:
`postgresql-force-rls-evidence-<run_id>-<run_attempt>`

A successful workflow job is execution evidence for the listed test
invariants; it does not independently approve the custom-GUC trust model.
Security review and PR governance remain required.

## 10. Governance decision

The migration and test code are implementation artifacts. They do not, by
themselves, establish a verified security posture.

Final acceptance requires execution against the dedicated database, review of
the test role's privileges and custom-setting trust boundary, inspection of CI
evidence, and approval through the repository's normal pull-request governance
process.

**Current status:** PENDING — runtime integration evidence has not yet been
produced.
