"""Standalone metadata-only HTTP telemetry collector with SQLite persistence."""
from __future__ import annotations

import hmac
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictStr, field_validator


class TelemetryIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: StrictStr = Field(min_length=1, max_length=80)
    model: StrictStr = Field(min_length=1, max_length=200)
    task_type: StrictStr = Field(min_length=1, max_length=80)
    elapsed_ms: StrictFloat | int = Field(ge=0, le=86_400_000)
    transport_success: StrictBool
    operation_success: StrictBool
    error_type: StrictStr | None = Field(default=None, max_length=100)

    @field_validator("provider", "model", "task_type")
    @classmethod
    def reject_blank_strings(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("field must not be blank")
        return value

    @field_validator("error_type")
    @classmethod
    def sanitize_error_type(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,99}", value):
            raise ValueError("error_type must be a class identifier, not free-form text")
        return value


def create_app(*, db_path: str | Path | None = None, api_key: str | None = None) -> FastAPI:
    resolved_path = Path(db_path or os.getenv("TELEMETRY_DB_PATH", "/data/telemetry.sqlite3"))
    resolved_key = api_key if api_key is not None else os.getenv("TELEMETRY_API_KEY", "")

    def connect() -> sqlite3.Connection:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(resolved_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        return connection

    with connect() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS telemetry_events (
                event_id TEXT PRIMARY KEY,
                received_at TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                task_type TEXT NOT NULL,
                elapsed_ms REAL NOT NULL,
                transport_success INTEGER NOT NULL,
                operation_success INTEGER NOT NULL,
                error_type TEXT
            )"""
        )

    app = FastAPI(title="ITGSNP Telemetry Collector", version="1.0.0")
    app.state.db_path = str(resolved_path)

    def require_api_key(authorization: Annotated[str | None, Header()] = None) -> None:
        if not resolved_key:
            raise HTTPException(status_code=503, detail="telemetry authentication is not configured")
        scheme, separator, token = (authorization or "").partition(" ")
        if not separator or scheme.lower() != "bearer" or not hmac.compare_digest(token, resolved_key):
            raise HTTPException(status_code=401, detail="invalid bearer credentials")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        try:
            with connect() as connection:
                connection.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="telemetry persistence unavailable") from None
        return {"status": "ok", "service": "telemetry-collector"}

    @app.get("/readyz")
    def readyz() -> dict[str, str]:
        healthz()
        return {"status": "ready"}

    @app.post("/v1/itgsnp/ingest", status_code=202)
    def ingest(
        event: TelemetryIngestRequest,
        _authorized: Annotated[None, __import__("fastapi").Depends(require_api_key)],
    ) -> dict[str, object]:
        event_id = str(uuid.uuid4())
        received_at = datetime.now(timezone.utc).isoformat()
        try:
            with connect() as connection:
                connection.execute(
                    """INSERT INTO telemetry_events (
                        event_id, received_at, provider, model, task_type, elapsed_ms,
                        transport_success, operation_success, error_type
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        event_id, received_at, event.provider, event.model, event.task_type,
                        float(event.elapsed_ms), int(event.transport_success),
                        int(event.operation_success), event.error_type,
                    ),
                )
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="telemetry persistence failed") from None
        return {"accepted": True, "event_id": event_id, "received_at": received_at}

    @app.get("/v1/itgsnp/events")
    def list_events(
        _authorized: Annotated[None, __import__("fastapi").Depends(require_api_key)],
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, object]:
        with connect() as connection:
            rows = connection.execute(
                """SELECT event_id, received_at, provider, model, task_type, elapsed_ms,
                          transport_success, operation_success, error_type
                   FROM telemetry_events ORDER BY received_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return {"events": [dict(row) for row in rows], "count": len(rows)}

    return app


app = create_app()
