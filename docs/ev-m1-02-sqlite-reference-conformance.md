# EV-M1-02 SQLite crash/replay reference conformance

## Scope

This increment exercises the existing `SQLiteControlPlaneStore` as a **reference conformance implementation only**. It does not establish PostgreSQL transactional-worker conformance, production readiness, or M1 verification.

## Worker and fault boundaries

`scripts/m1_sqlite_crash_replay_worker.py` is a deliberately small subprocess worker using the repository's existing store. The pytest harness sends an actual process kill after the worker reaches one of these durable boundaries:

1. After the real `execute_effect` INSERT, while its SQLite transaction is still open and before commit.
2. After `execute_effect` has committed its effect row.
3. After an idempotent replay has returned the original receipt.

The fourth case checks that reuse of an effect key with different argument digest is rejected and does not create another effect.

## Required assertions

- SQLite WAL recovery permits the process to restart against the same database file.
- A SIGKILL after the effect INSERT but before transaction commit leaves zero effect rows after WAL recovery; restart creates exactly one.
- A crash after effect commit leaves one effect row; restart returns the same receipt as a duplicate.
- Repeated replay preserves the original receipt and effect count of one.
- Conflicting arguments for the same effect key raise `IdempotencyConflict`.

## CI evidence

The governed CI workflow runs exactly four EV-M1-02 tests and writes a dedicated JUnit file to:

`artifacts/m1/EV-M1-02/junit.xml`

The artifact upload runs with `if: always()` so failure evidence is retained. This JUnit is a gate-specific execution record; it is not, by itself, a complete M1 EvidenceRecord or an independent attestation.

## Explicit limitations

- The target is SQLite/WAL, not PostgreSQL.
- The test effect is a local database record, not a real external side effect. Exactly-once semantics are asserted only for the store's idempotent effect ledger.
- The harness validates the three selected crash boundaries, not all possible OS/process/storage failure modes.
- EV-M1-02 remains `UNVERIFIED` pending integration into the strict producer/validator lifecycle and the remaining M1 acceptance controls.
