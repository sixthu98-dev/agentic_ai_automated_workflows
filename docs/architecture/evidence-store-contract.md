# ARAS Provider-Neutral EvidenceStore Contract

**Status:** Initial contract baseline  
**Scope:** P1 immutable evidence registration; P0 Release Manifest remains a separate, versioned artifact.  
**Compatibility:** No native runtime adapter or SDK interface changes.

## Boundary

EvidenceStore is an independent **Evidence Lifecycle** boundary. It is not a
runtime adapter, an IPL component, a knowledge base, or a database abstraction.

- IPL retains system-wide intelligence and governance authority.
- Stateful Orchestrator coordinates execution and invokes governed services.
- EvidenceStore owns evidence registration, original-byte retrieval, provenance,
  and append-only verification history.
- A persistence backend stores metadata and/or bytes, but the database remains
  only the Persistence Substrate.
- Native LangGraph, OpenAI Agents SDK, and Google ADK adapters remain unchanged.

## Contract surface

Python contract: `src/aras_evidence/contracts.py`

- `EvidenceRegistration`: tenant and source provenance, original bytes,
  content type, collection time, optional reported digest, retention, trace ID.
- `EvidenceRecord`: immutable identity and provenance, storage URI, byte size,
  independently computed SHA-256, reported digest, and current status.
- `EvidenceVerificationEvent`: append-only verification result. Re-verification
  creates a new event; it never rewrites the original record or earlier event.
- `EvidenceStore`: asynchronous register, tenant-scoped get/read, append
  verification, and verification-history retrieval.

## Required semantics

1. **Original bytes:** preserve the exact byte sequence supplied by the collector.
2. **Independent integrity:** compute SHA-256 from the retrieved bytes; never
   treat provider-reported metadata as independent verification.
3. **Idempotency:** registration identity is
   `(tenant_id, source_system, source_artifact_id)`. Same identity and same
   digest returns the existing record; same identity with a different digest
   is a conflict and must not overwrite bytes.
4. **Tenant isolation:** every record lookup, content read, and verification
   history query is tenant-scoped. Cross-tenant access fails closed.
5. **Append-only history:** verification outcomes are events. A later check
   appends a new event and does not mutate the original evidence.
6. **Status vocabulary:** `PENDING`, `VERIFIED`, `MISMATCH`, `REJECTED`.
   `VERIFIED` is valid only when independently computed and reported digests
   match. Mismatch must be quarantined from acceptance.
7. **Retention:** expiry metadata is explicit. Expiry policy must not silently
   rewrite evidence; archival/deletion policy is a separately governed action.
8. **No mutation API:** the provider-neutral interface deliberately exposes no
   update or delete method.

## Registration lifecycle

`COLLECTED → REGISTERED(PENDING) → VERIFIED | MISMATCH | REJECTED`

Re-verification appends a new verification event. Current status is derived from
the authoritative verification history under implementation-defined concurrency
control. Original bytes and provenance remain stable.

## P0 Release Manifest separation

The P0 manifest binds repository, tested source SHA, integration SHA, PR, run
and attempt, job results, Python and SDK pins, artifact inventory, JUnit/report
paths, and `production_approval: NOT_GRANTED`. It is versioned and append-only.
It references EvidenceStore records; it does not replace them.

## Initial implementation exclusions

This contract does not select S3, PostgreSQL, SQLite, object storage, or any
other vendor. It does not implement production encryption, KMS, RLS, signed
attestations, retention workers, or IPL/Gateway authorization. Those remain
implementation and production-readiness gates.

## Acceptance tests required for implementations

- exact-byte round trip and independent SHA-256 verification;
- duplicate registration with matching digest is idempotent;
- duplicate source identity with changed bytes is rejected without overwrite;
- cross-tenant get/read/history access fails closed;
- verification history is append-only;
- malformed digests and invalid status transitions are rejected;
- expired/unavailable source artifacts are not represented as successfully
  preserved;
- no update/delete operation is exposed.


## PostgreSQL staging implementation

The first implementation target is the explicitly approved non-production
staging environment:

- GitHub Environment: `aras-evidence-staging`
- Database: `aras_evidence`
- Runtime secret reference: `ARAS_EVIDENCE_DATABASE_URL`
- Tenant scope: `aras-evidence-ci`

Implementation files:

- Migration: `migrations/002_aras_evidence_store.sql`
- Adapter: `src/aras_evidence/postgres.py`
- Integration tests: `tests/integration/test_postgres_evidence_store.py`
- Original artifact registrar: `scripts/register_preserved_evidence.py`

The staging adapter stores original ZIP bytes in PostgreSQL `BYTEA` alongside
metadata. Both evidence and verification-event tables use FORCE ROW LEVEL
SECURITY. Tenant identity is resolved from the authenticated PostgreSQL
`session_user` through a SECURITY DEFINER function and an administrator-owned
login-role-to-tenant mapping table. The runtime role cannot read or alter that
mapping and cannot override its tenant by setting a custom session GUC. The
runtime role receives SELECT and INSERT only on the evidence tables; database
triggers reject UPDATE and DELETE. Registration independently computes
SHA-256, is idempotent for the source identity, and rejects a changed digest.
Verification history is append-only and the current status is read from the
latest verification event.

The registrar accepts the preservation manifest and directory containing the
four original ZIP files. Before registration it validates the whole-file SHA-256,
byte size, ZIP integrity, and every declared ZIP-entry size and digest. After
registration it reads the bytes back from PostgreSQL and compares both the byte
sequence and SHA-256 before appending a VERIFIED event. It does not extract,
recompress, rewrite, or normalize the original ZIP bytes.

Example invocation (run only in an approved environment with the secret
provisioned in the process environment):

```bash
export ARAS_EVIDENCE_DATABASE_URL='(load from approved secret manager)'
export ARAS_EVIDENCE_TENANT_ID='aras-evidence-ci'
python scripts/register_preserved_evidence.py \
  --manifest /secure/path/aras-run-49375315968-preservation-manifest.json \
  --artifact-dir /secure/path
```

The workflow's PostgreSQL integration job uses an ephemeral CI database and
a generated test-only application password. It maps the test login principal
to `aras-evidence-ci`, verifies FORCE RLS, and attempts a custom-GUC tenant
override against a separately seeded tenant row. The test proves that the
override cannot reveal the other tenant's evidence. This ephemeral database
is not the durable staging destination. The staging
secret reference must be provisioned in the GitHub Environment by an authorized
administrator. No database credential is stored in source control.

This PostgreSQL BYTEA implementation is a staging backend, not a production
storage certification. Production encryption/KMS, backup/restore, independent
attestation, operational retention controls, IPL/Gateway authorization, and
separate production approval remain open gates. `production_approval` remains
`NOT_GRANTED`.


## One-time staging registration procedure

The repository now provides an opt-in manual workflow-dispatch path. It downloads
the four original ZIP archives directly from GitHub Actions run
`49375315968` using a read-only Actions token, checks the pinned artifact IDs,
names, sizes, GitHub SHA-256 metadata, and independently computed ZIP digests,
then invokes the same read-back-verifying registrar. The GitHub token is not
forwarded to the signed artifact-download host.

Before dispatch, an authorized database administrator must:

1. Create the `aras_evidence` database and apply
   `migrations/002_aras_evidence_store.sql` using a migration-owner connection.
2. Create a dedicated login role with `NOSUPERUSER NOBYPASSRLS`, and bind that
   login to the approved tenant. For example (replace the role name and manage
   the password through the approved secret manager):

   ```sql
   CREATE ROLE aras_evidence_runtime LOGIN
     NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
   INSERT INTO aras_evidence_tenant_principals (db_role, tenant_id)
     VALUES ('aras_evidence_runtime', 'aras-evidence-ci');
   GRANT USAGE ON SCHEMA public TO aras_evidence_runtime;
   GRANT EXECUTE ON FUNCTION aras_evidence_current_tenant() TO aras_evidence_runtime;
   GRANT SELECT, INSERT ON aras_evidence_records,
     aras_evidence_verification_events TO aras_evidence_runtime;
   ```

   Do not grant UPDATE, DELETE, or access to
   `aras_evidence_tenant_principals`.
3. Store the complete connection string in GitHub Environment
   `aras-evidence-staging` as secret `ARAS_EVIDENCE_DATABASE_URL`. Require
   SSL for the staging database connection.

Then run **Actions → Governed Engineering Control Loop → Run workflow** on
`feat/aras-evidence-store-contract-20261215` and explicitly set
`register_preserved_evidence=true`. The registration job is skipped for normal
pushes and for workflow dispatches where the input is false. It fails closed
if the secret is missing, the database role is not correctly tenant-mapped,
the original artifacts have expired, or any digest/read-back check fails.

The CI integration tests use a disposable PostgreSQL database. They do not
apply the migration to the staging database, do not create the staging secret,
and do not count as durable artifact registration.
