from __future__ import annotations

import os
import socket
import threading
import time

import jwt
import pytest
import uvicorn
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from integrations.trusted_connection_broker.app import create_app
from integrations.trusted_connection_broker.service import TenantConnectionBroker, _reset_connection
from orchestration.runtime_app import create_app as create_orchestrator_app


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("DATABASE_URL") or not os.getenv("BROKER_TEST_JWT_SECRET"),
        reason="requires PostgreSQL broker integration environment",
    ),
]


def _broker() -> TenantConnectionBroker:
    database_url = os.environ["DATABASE_URL"]
    signing_key = bytes.fromhex(os.environ["TENANT_CONTEXT_SIGNING_KEY_HEX"])
    jwt_key = os.environ["BROKER_TEST_JWT_SECRET"]
    pool = ConnectionPool(
        conninfo=database_url, min_size=1, max_size=1, timeout=5,
        reset=_reset_connection, open=True,
    )
    return TenantConnectionBroker(
        database_url=database_url,
        jwt_verification_key=jwt_key,
        jwt_issuer="https://broker-ci.example.test",
        jwt_audience="trusted-connection-broker",
        jwt_algorithms=("HS256",),
        principal_to_tenant={"principal-a": "tenant-a", "principal-b": "tenant-b"},
        signing_key=signing_key,
        signing_key_id=os.environ["TENANT_CONTEXT_KEY_ID"],
        pool=pool,
    )


def _token(subject: str = "principal-a", claimed_tenant: str = "tenant-b") -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": subject, "tenant_id": claimed_tenant,
         "iss": "https://broker-ci.example.test", "aud": "trusted-connection-broker",
         "iat": now, "exp": now + 120},
        os.environ["BROKER_TEST_JWT_SECRET"], algorithm="HS256",
    )


def test_broker_authenticates_maps_signs_and_verifies_with_postgres() -> None:
    broker = _broker()
    app = create_app(broker=broker, service_token="ci-broker-service-token")
    try:
        # Seed stale session-level state. Returning this backend to the pool must
        # run RESET ALL before the broker reuses it for the authenticated request.
        with broker._pool.connection() as connection:
            with connection.transaction():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_tenant_id', %s, false)",
                        ("stale-session-tenant",),
                    )
        with TestClient(app) as client:
            response = client.post(
                "/v1/tenant-context/inspect",
                headers={"X-Broker-Service-Token": "ci-broker-service-token", "X-Identity-Token": _token()},
            )
            assert response.status_code == 200, response.text
            payload = response.json()
            assert payload["principal_id"] == "principal-a"
            assert payload["tenant_id"] == "tenant-a"
            assert payload["database_verified_tenant_id"] == "tenant-a"
            assert payload["connection_context_cleared"] is True

            # The same single pooled backend is reused; a later tenant-B request
            # cannot inherit tenant-A's transaction-local context.
            response_b = client.post(
                "/v1/tenant-context/inspect",
                headers={"X-Broker-Service-Token": "ci-broker-service-token", "X-Identity-Token": _token("principal-b")},
            )
            assert response_b.status_code == 200, response_b.text
            assert response_b.json()["database_verified_tenant_id"] == "tenant-b"
            assert response_b.json()["connection_context_cleared"] is True
    finally:
        broker.close()


def test_broker_rejects_unmapped_principal_and_missing_service_auth() -> None:
    broker = _broker()
    app = create_app(broker=broker, service_token="ci-broker-service-token")
    try:
        with TestClient(app) as client:
            denied = client.post(
                "/v1/tenant-context/inspect",
                headers={"X-Broker-Service-Token": "ci-broker-service-token", "X-Identity-Token": _token("unmapped")},
            )
            assert denied.status_code == 401
            unauthenticated = client.post(
                "/v1/tenant-context/inspect", headers={"X-Identity-Token": _token()}
            )
            assert unauthenticated.status_code == 401
    finally:
        broker.close()


def test_orchestrator_to_broker_to_postgres_over_http(monkeypatch, tmp_path) -> None:
    broker = _broker()
    broker_app = create_app(broker=broker, service_token="ci-broker-service-token")
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    port = listener.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(broker_app, log_level="error", lifespan="off")
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [listener]}, daemon=True
    )
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "trusted broker HTTP server did not start"

        service_token_file = tmp_path / "broker-service-token"
        service_token_file.write_text("ci-broker-service-token", encoding="utf-8")
        monkeypatch.setenv(
            "TRUSTED_CONNECTION_BROKER_URL", f"http://127.0.0.1:{port}"
        )
        monkeypatch.setenv("BROKER_SERVICE_TOKEN_FILE", str(service_token_file))
        orchestrator_app = create_orchestrator_app(api_key="ci-orchestrator-token")
        with TestClient(orchestrator_app) as client:
            response = client.post(
                "/v1/security/tenant-context/inspect",
                headers={
                    "Authorization": "Bearer ci-orchestrator-token",
                    "X-Identity-Token": _token(),
                },
            )
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["principal_id"] == "principal-a"
        assert payload["tenant_id"] == "tenant-a"
        assert payload["database_verified_tenant_id"] == "tenant-a"
        assert payload["connection_context_cleared"] is True
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        listener.close()
        broker.close()
