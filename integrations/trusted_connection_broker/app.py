"""HTTP boundary for the isolated trusted connection broker."""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from integrations.security.tenant_identity import TenantIdentityError
from integrations.trusted_connection_broker.service import TenantConnectionBroker


class TenantContextResult(BaseModel):
    principal_id: str
    tenant_id: str
    database_verified_tenant_id: str
    connection_context_cleared: bool


def create_app(*, broker: TenantConnectionBroker, service_token: str) -> FastAPI:
    if not service_token:
        raise ValueError("broker service token is required")
    app = FastAPI(title="Trusted PostgreSQL Connection Broker", version="1.0.0")
    app.state.broker = broker
    app.state.service_token = service_token
    app.add_event_handler("shutdown", broker.close)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "trusted-connection-broker"}

    @app.post("/v1/tenant-context/inspect", response_model=TenantContextResult)
    def inspect_tenant_context(
        x_broker_service_token: Annotated[str | None, Header()] = None,
        x_identity_token: Annotated[str | None, Header()] = None,
    ) -> TenantContextResult:
        if not x_broker_service_token or not hmac.compare_digest(
            x_broker_service_token, app.state.service_token
        ):
            raise HTTPException(status_code=401, detail="broker service authentication failed")
        if not x_identity_token:
            raise HTTPException(status_code=401, detail="identity token is required")
        try:
            result = app.state.broker.inspect_authenticated_tenant(x_identity_token)
        except TenantIdentityError:
            raise HTTPException(status_code=401, detail="identity verification failed") from None
        except PermissionError:
            raise HTTPException(status_code=403, detail="tenant context verification failed") from None
        except Exception:
            raise HTTPException(status_code=503, detail="broker database operation failed") from None
        return TenantContextResult(**result)

    return app


def create_app_from_environment() -> FastAPI:
    broker = TenantConnectionBroker.from_secret_files()
    service_token_path = os.getenv("BROKER_SERVICE_TOKEN_FILE", "/run/secrets/broker_service_token")
    service_token = Path(service_token_path).read_text(encoding="utf-8").strip()
    return create_app(broker=broker, service_token=service_token)
