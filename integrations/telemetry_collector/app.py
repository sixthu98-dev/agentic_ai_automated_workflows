"""Standalone metadata-only HTTP telemetry collector with SQLite persistence."""
from __future__ import annotations

import hmac
from contextlib import closing
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, field_validator, model_validator

from integrations.http_error_sanitization import add_validation_error_sanitizer


SUPPORTED_PROVIDERS = frozenset({"perplexity"})
SUPPORTED_TASK_TYPES = frozenset({"chat_completion"})
SUPPORTED_MODELS = frozenset({"perplexity/glm-5.3"})
MODEL_IDENTIFIER_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}/[A-Za-z0-9][A-Za-z0-9._-]{0,119}"
)


class TelemetryIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: StrictStr = Field(min_length=1, max_length=80)
    model: StrictStr = Field(min_length=1, max_length=200)
    task_type: StrictStr = Field(min_length=1, max_length=80)
    elapsed_ms: StrictFloat | StrictInt = Field(ge=0, le=86_400_000)
    transport_success: StrictBool
    operation_success: StrictBool
    error_type: StrictStr | None = Field(default=None, max_length=100)

    @field_validator("provider")
    @classmethod
    def validate_provider_identifier(cls, value: str) -> str:
        if value not in SUPPORTED_PROVIDERS:
            raise ValueError("provider is not in the telemetry allowlist")
        return value

    @field_validator("model")
    @classmethod
    def validate_model_identifier(cls, value: str) -> str:
        if value not in SUPPORTED_MODELS or not MODEL_IDENTIFIER_PATTERN.fullmatch(value):
            raise ValueError("model is not an approved provider/model identifier")
        return value

    @field_validator("task_type")
    @classmethod
    def validate_task_type(cls, value: str) -> str:
        if value not in SUPPORTED_TASK_TYPES:
            raise ValueError("task_type is not in the telemetry allowlist")
        return value

    @model_validator(mode="after")
    def validate_model_provider_namespace(self) -> "TelemetryIngestRequest":
        model_provider = self.model.split("/", maxsplit=1)[0].lower()
        if model_provider != self.provider:
            raise ValueError("model namespace must match provider")
        return self

    @field_validator("error_type")
    @classmethod
    def sanitize_error_type(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,99}", value):
            raise ValueError("error_type must be a class identifier, not free-form text")
        return value


def create_app(*, db_path: str | Path | None = None, api_key: str | None = None) -> FastAPI:
    resolved_path = Path(db_path or os.getenv("TELEMETRY_DB_PATH", ".runtime/telemetry.sqlite3"))
    resolved_key = api_key if api_key is not None else os.getenv("TELEMETRY_API_KEY", "")

    def connect() -> sqlite3.Connection:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(resolved_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        return connection

    with closing(connect()) as connection, connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS telemetry_events (
                event_id TEXT PRIMARY KEY, received_at TEXT NOT NULL,
                provider TEXT NOT NULL, model TEXT NOT NULL, task_type TEXT NOT NULL,
                elapsed_ms REAL NOT NULL, transport_success INTEGER NOT NULL,
                operation_success INTEGER NOT NULL, error_type TEXT
            )"""
        )

    app = FastAPI(title="ITGSNP Telemetry Collector", version="1.0.0")
    add_validation_error_sanitizer(app)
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
            with closing(connect()) as connection, connection:
                connection.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="telemetry persistence unavailable") from None
        return {"status": "ok", "service": "telemetry-collector"}

    @app.get("/readyz")
    def readyz() -> dict[str, str]:
        healthz()
        return {"status": "ready"}

    @app.post("/v1/itgsnp/ingest", status_code=202, dependencies=[Depends(require_api_key)])
    def ingest(event: TelemetryIngestRequest) -> dict[str, object]:
        event_id = str(uuid.uuid4())
        received_at = datetime.now(timezone.utc).isoformat()
        try:
            with closing(connect()) as connection, connection:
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

    @app.get("/v1/itgsnp/events", dependencies=[Depends(require_api_key)])
    def list_events(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, object]:
        with closing(connect()) as connection, connection:
            rows = connection.execute(
                """SELECT event_id, received_at, provider, model, task_type, elapsed_ms,
                          transport_success, operation_success, error_type
                   FROM telemetry_events ORDER BY received_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return {"events": [dict(row) for row in rows], "count": len(rows)}

    return app


app = create_app()
