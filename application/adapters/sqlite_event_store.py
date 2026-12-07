"""Append-only SQLite execution-event adapter for local/dev environments."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from application.ports import ExecutionEvent


class SQLiteExecutionEventStore:
    """Persist governance and tool-execution events in an append-only table.

    This is a runnable local adapter, not a substitute for the production
    database, tenancy, retention or encryption design.
    """

    def __init__(self, database: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(database), timeout=5)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS execution_events (
                event_id TEXT PRIMARY KEY,
                execution_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                trace_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                event_type TEXT NOT NULL,
                outcome TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                details_json TEXT NOT NULL
            )
            """
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_execution_events_scope "
            "ON execution_events (tenant_id, execution_id, occurred_at)"
        )
        self._connection.commit()

    def append_event(self, event: ExecutionEvent) -> None:
        details_json = json.dumps(
            dict(event.details), sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        with self._connection:
            self._connection.execute(
                """INSERT INTO execution_events (
                    event_id, execution_id, tenant_id, trace_id, tool_name,
                    event_type, outcome, occurred_at, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event.event_id, event.execution_id, event.tenant_id,
                    event.trace_id, event.tool_name, event.event_type,
                    event.outcome, event.occurred_at, details_json,
                ),
            )

    def list_for_execution(
        self, execution_id: str, tenant_id: str
    ) -> tuple[ExecutionEvent, ...]:
        rows = self._connection.execute(
            """SELECT * FROM execution_events
               WHERE execution_id = ? AND tenant_id = ?
               ORDER BY rowid ASC""",
            (execution_id, tenant_id),
        ).fetchall()
        return tuple(
            ExecutionEvent(
                event_id=row["event_id"],
                execution_id=row["execution_id"],
                tenant_id=row["tenant_id"],
                trace_id=row["trace_id"],
                tool_name=row["tool_name"],
                event_type=row["event_type"],
                outcome=row["outcome"],
                occurred_at=row["occurred_at"],
                details=json.loads(row["details_json"]),
            )
            for row in rows
        )

    def close(self) -> None:
        self._connection.close()
