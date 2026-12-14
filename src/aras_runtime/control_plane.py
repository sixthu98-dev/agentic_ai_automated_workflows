"""SQLite-backed reference StateRepository, checkpoint store and audit ledger."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

from .contracts import RuntimeEvent, RuntimeRequest, RunStatus
from .errors import (
    AuditIntegrityError, CheckpointIntegrityError, IdempotencyConflict,
    RunNotFound, StateConflict, TenantBoundaryViolation,
)


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _event_dict(event: RuntimeEvent) -> dict[str, Any]:
    data = asdict(event)
    data["payload"] = dict(event.payload)
    data["evidence_refs"] = list(event.evidence_refs)
    return data


class SQLiteControlPlaneStore:
    """Small durable conformance store. Replace with the enterprise StateRepository in production."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    tenant_id TEXT NOT NULL, run_id TEXT NOT NULL, workflow_id TEXT NOT NULL,
                    workflow_version TEXT NOT NULL, principal_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL, correlation_id TEXT NOT NULL,
                    policy_context_ref TEXT NOT NULL, request_json TEXT NOT NULL,
                    status TEXT NOT NULL, state_version INTEGER NOT NULL,
                    runtime_name TEXT NOT NULL, runtime_version TEXT NOT NULL,
                    checkpoint_ref TEXT, PRIMARY KEY (tenant_id, run_id),
                    UNIQUE (tenant_id, workflow_id, idempotency_key)
                );
                CREATE TABLE IF NOT EXISTS checkpoints (
                    checkpoint_ref TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, run_id TEXT NOT NULL,
                    workflow_version TEXT NOT NULL, state_json TEXT NOT NULL,
                    state_sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
                    FOREIGN KEY (tenant_id, run_id) REFERENCES runs(tenant_id, run_id)
                );
                CREATE TABLE IF NOT EXISTS events (
                    tenant_id TEXT NOT NULL, run_id TEXT NOT NULL, sequence_no INTEGER NOT NULL,
                    event_id TEXT NOT NULL UNIQUE, event_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                    PRIMARY KEY (tenant_id, run_id, sequence_no),
                    FOREIGN KEY (tenant_id, run_id) REFERENCES runs(tenant_id, run_id)
                );
                CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
                    BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
                    BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
                CREATE TABLE IF NOT EXISTS approvals (
                    token_sha256 TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, run_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL, resource_scope_json TEXT NOT NULL, arguments_json TEXT NOT NULL,
                    arguments_sha256 TEXT NOT NULL, effect_key TEXT NOT NULL,
                    policy_context_ref TEXT NOT NULL, expires_at TEXT NOT NULL, status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS effects (
                    tenant_id TEXT NOT NULL, tool_name TEXT NOT NULL, effect_key TEXT NOT NULL,
                    arguments_sha256 TEXT NOT NULL, result_json TEXT NOT NULL, receipt_ref TEXT NOT NULL,
                    committed_at TEXT NOT NULL, PRIMARY KEY (tenant_id, tool_name, effect_key)
                );
            """)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
            except Exception:
                self._db.rollback()
                raise
            else:
                self._db.commit()

    def create_run(self, request: RuntimeRequest, runtime: str, runtime_version: str) -> tuple[dict[str, Any], bool]:
        body = {
            "tenant_id": request.tenant_id, "principal_id": request.principal_id,
            "run_id": request.run_id, "workflow_id": request.workflow_id,
            "workflow_version": request.workflow_version, "idempotency_key": request.idempotency_key,
            "correlation_id": request.correlation_id, "goal": request.goal,
            "input": dict(request.input), "policy_context_ref": request.policy_context_ref,
            "runtime_profile": request.runtime_profile, "traceparent": request.traceparent,
            "context_refs": list(request.context_refs), "evidence_refs": list(request.evidence_refs),
            "metadata": dict(request.metadata),
        }
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as db:
            duplicate = db.execute(
                "SELECT * FROM runs WHERE tenant_id=? AND workflow_id=? AND idempotency_key=?",
                (request.tenant_id, request.workflow_id, request.idempotency_key),
            ).fetchone()
            if duplicate:
                existing = dict(duplicate)
                if existing["request_json"] != canonical_json(body):
                    raise IdempotencyConflict("idempotency key reused with a different request")
                return existing, True
            db.execute(
                """INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)""",
                (request.tenant_id, request.run_id, request.workflow_id, request.workflow_version,
                 request.principal_id, request.idempotency_key, request.correlation_id,
                 request.policy_context_ref, canonical_json(body), RunStatus.ACCEPTED.value, 1,
                 runtime, runtime_version),
            )
            row = db.execute("SELECT * FROM runs WHERE tenant_id=? AND run_id=?",
                             (request.tenant_id, request.run_id)).fetchone()
            return dict(row), False

    def get_run(self, tenant_id: str, run_id: str) -> dict[str, Any]:
        row = self._db.execute("SELECT * FROM runs WHERE tenant_id=? AND run_id=?",
                               (tenant_id, run_id)).fetchone()
        if row is None:
            raise RunNotFound("run not found in tenant scope")
        return dict(row)

    def transition(self, tenant_id: str, run_id: str, expected_version: int, status: RunStatus) -> dict[str, Any]:
        with self.transaction() as db:
            row = db.execute("SELECT * FROM runs WHERE tenant_id=? AND run_id=?",
                             (tenant_id, run_id)).fetchone()
            if row is None:
                raise RunNotFound("run not found in tenant scope")
            if int(row["state_version"]) != expected_version:
                raise StateConflict("run state version changed")
            db.execute("UPDATE runs SET status=?, state_version=? WHERE tenant_id=? AND run_id=?",
                       (status.value, expected_version + 1, tenant_id, run_id))
            updated = db.execute("SELECT * FROM runs WHERE tenant_id=? AND run_id=?",
                                 (tenant_id, run_id)).fetchone()
            return dict(updated)

    def save_checkpoint(self, tenant_id: str, run_id: str, workflow_version: str, state: Mapping[str, Any]) -> str:
        row = self.get_run(tenant_id, run_id)
        if row["workflow_version"] != workflow_version:
            raise CheckpointIntegrityError("workflow version mismatch")
        raw = canonical_json(dict(state))
        ref = "checkpoint:" + str(uuid.uuid4())
        with self.transaction() as db:
            db.execute(
                "INSERT INTO checkpoints VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ref, tenant_id, run_id, workflow_version, raw, hashlib.sha256(raw.encode()).hexdigest(),
                 datetime.now(timezone.utc).isoformat()),
            )
            db.execute("UPDATE runs SET checkpoint_ref=? WHERE tenant_id=? AND run_id=?",
                       (ref, tenant_id, run_id))
        return ref

    def load_checkpoint(self, tenant_id: str, run_id: str, ref: str, workflow_version: str) -> dict[str, Any]:
        row = self._db.execute(
            "SELECT * FROM checkpoints WHERE checkpoint_ref=? AND tenant_id=? AND run_id=?",
            (ref, tenant_id, run_id),
        ).fetchone()
        if row is None:
            raise TenantBoundaryViolation("checkpoint not found in tenant/run scope")
        if row["workflow_version"] != workflow_version:
            raise CheckpointIntegrityError("checkpoint workflow version mismatch")
        if hashlib.sha256(row["state_json"].encode()).hexdigest() != row["state_sha256"]:
            raise CheckpointIntegrityError("checkpoint digest mismatch")
        return json.loads(row["state_json"])

    def append_event(self, event: RuntimeEvent) -> dict[str, Any]:
        payload = dict(event.payload)
        forbidden = ("password", "passwd", "secret", "access_token", "refresh_token",
                     "api_key", "private_key", "authorization", "bearer")
        def contains_secret(value: Any) -> bool:
            if isinstance(value, Mapping):
                return any(any(word in str(key).lower() for word in forbidden) or contains_secret(child)
                           for key, child in value.items())
            if isinstance(value, (list, tuple)):
                return any(contains_secret(item) for item in value)
            return False
        if contains_secret(payload):
            raise AuditIntegrityError("audit payload contains a prohibited secret field")
        data = _event_dict(event)
        raw = canonical_json(data)
        with self.transaction() as db:
            last = db.execute(
                "SELECT sequence_no, event_hash FROM events WHERE tenant_id=? AND run_id=? ORDER BY sequence_no DESC LIMIT 1",
                (event.tenant_id, event.run_id),
            ).fetchone()
            expected = 1 if last is None else int(last["sequence_no"]) + 1
            if event.sequence_no != expected:
                raise AuditIntegrityError("audit sequence is not contiguous")
            previous = "0" * 64 if last is None else str(last["event_hash"])
            event_hash = hashlib.sha256((previous + raw).encode()).hexdigest()
            db.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (event.tenant_id, event.run_id, event.sequence_no, event.event_id, raw, previous, event_hash))
        return {"event_hash": event_hash, "previous_hash": previous}

    def list_events(self, tenant_id: str, run_id: str, after_sequence: int = 0) -> list[RuntimeEvent]:
        rows = self._db.execute(
            "SELECT event_json FROM events WHERE tenant_id=? AND run_id=? AND sequence_no>? ORDER BY sequence_no",
            (tenant_id, run_id, after_sequence),
        ).fetchall()
        result = []
        for row in rows:
            data = json.loads(row["event_json"])
            data["evidence_refs"] = tuple(data.get("evidence_refs", ()))
            result.append(RuntimeEvent(**data))
        return result

    def verify_audit_chain(self, tenant_id: str, run_id: str) -> bool:
        rows = self._db.execute(
            "SELECT * FROM events WHERE tenant_id=? AND run_id=? ORDER BY sequence_no",
            (tenant_id, run_id),
        ).fetchall()
        previous = "0" * 64
        for index, row in enumerate(rows, start=1):
            if row["sequence_no"] != index or row["previous_hash"] != previous:
                return False
            actual = hashlib.sha256((previous + row["event_json"]).encode()).hexdigest()
            if actual != row["event_hash"]:
                return False
            previous = actual
        return bool(rows)

    def save_approval(self, token_hash: str, intent: Mapping[str, Any], expires_at: str) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT INTO approvals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')""",
                (token_hash, intent["tenant_id"], intent["run_id"], intent["tool_name"],
                 canonical_json(intent["resource_scope"]), canonical_json(intent["arguments"]),
                 intent["arguments_sha256"], intent["effect_key"], intent["policy_context_ref"], expires_at),
            )

    def get_approval(self, token_hash: str) -> dict[str, Any] | None:
        row = self._db.execute("SELECT * FROM approvals WHERE token_sha256=?", (token_hash,)).fetchone()
        return None if row is None else dict(row)

    def resolve_approval(self, token_hash: str, status: str) -> None:
        with self.transaction() as db:
            changed = db.execute("UPDATE approvals SET status=? WHERE token_sha256=? AND status='PENDING'",
                                 (status, token_hash)).rowcount
            if changed != 1:
                raise StateConflict("approval is missing or already resolved")

    def execute_effect(self, tenant_id: str, tool_name: str, effect_key: str,
                       arguments_sha256: str, result: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        with self.transaction() as db:
            existing = db.execute(
                "SELECT * FROM effects WHERE tenant_id=? AND tool_name=? AND effect_key=?",
                (tenant_id, tool_name, effect_key),
            ).fetchone()
            if existing:
                if existing["arguments_sha256"] != arguments_sha256:
                    raise IdempotencyConflict("effect key reused with different canonical arguments")
                return {"receipt_ref": existing["receipt_ref"], "result": json.loads(existing["result_json"])}, True
            receipt = "receipt:" + str(uuid.uuid4())
            db.execute("INSERT INTO effects VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (tenant_id, tool_name, effect_key, arguments_sha256, canonical_json(dict(result)),
                        receipt, datetime.now(timezone.utc).isoformat()))
            return {"receipt_ref": receipt, "result": dict(result)}, False

    def effect_count(self, tenant_id: str, tool_name: str, effect_key: str) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) AS n FROM effects WHERE tenant_id=? AND tool_name=? AND effect_key=?",
            (tenant_id, tool_name, effect_key),
        ).fetchone()
        return int(row["n"])

    def tamper_event_for_test(self, tenant_id: str, run_id: str, sequence_no: int) -> None:
        # Test-only tamper helper deliberately removes the append-only trigger so
        # the hash verifier's detection path can be exercised.
        with self.transaction() as db:
            db.execute("DROP TRIGGER IF EXISTS events_no_update")
            row = db.execute(
                "SELECT event_json FROM events WHERE tenant_id=? AND run_id=? AND sequence_no=?",
                (tenant_id, run_id, sequence_no),
            ).fetchone()
            if row is None:
                raise RunNotFound("audit event not found")
            payload = json.loads(row["event_json"])
            payload["payload"]["test_tamper"] = True
            db.execute("UPDATE events SET event_json=? WHERE tenant_id=? AND run_id=? AND sequence_no=?",
                       (canonical_json(payload), tenant_id, run_id, sequence_no))
            db.execute("""CREATE TRIGGER events_no_update BEFORE UPDATE ON events
                          BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END""")
