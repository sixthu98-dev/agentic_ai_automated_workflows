"""Broker-owned PostgreSQL pool with JWT-to-tenant context enforcement."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from psycopg_pool import ConnectionPool

from integrations.security.tenant_context import sign_tenant_context
from integrations.security.tenant_identity import TenantIdentityResolver

_CONTEXT_SETTINGS = (
    "app.current_tenant_id",
    "app.current_principal_id",
    "app.tenant_context_issued_at",
    "app.tenant_context_nonce",
    "app.tenant_context_key_id",
    "app.tenant_context_signature",
)


def _read_secret(path: str) -> str:
    value = Path(path).read_text(encoding="utf-8").strip()
    if not value:
        raise RuntimeError(f"required secret file is empty: {path}")
    return value


def _reset_connection(connection: Any) -> None:
    """Clear session state before a broker-owned connection returns to the pool."""
    if connection.info.transaction_status.name != "IDLE":
        connection.rollback()
    connection.execute("RESET ALL")
    connection.commit()


class TenantConnectionBroker:
    """Authenticate a principal, sign its mapped tenant, and verify it in PostgreSQL."""

    def __init__(
        self,
        *,
        database_url: str,
        jwt_verification_key: str,
        jwt_issuer: str,
        jwt_audience: str,
        jwt_algorithms: tuple[str, ...],
        principal_to_tenant: dict[str, str],
        signing_key: bytes,
        signing_key_id: str,
        pool: ConnectionPool | None = None,
    ) -> None:
        self._identity = TenantIdentityResolver(
            verification_key=jwt_verification_key,
            issuer=jwt_issuer,
            audience=jwt_audience,
            algorithms=jwt_algorithms,
            principal_to_tenant=principal_to_tenant,
        )
        if len(signing_key) < 32:
            raise ValueError("broker signing key must contain at least 256 bits")
        self._signing_key = signing_key
        self._signing_key_id = signing_key_id
        self._pool = pool or ConnectionPool(
            conninfo=database_url,
            min_size=1,
            max_size=4,
            timeout=5,
            reset=_reset_connection,
            open=True,
        )
        self._owns_pool = True
        self._closed = False

    @classmethod
    def from_secret_files(cls) -> "TenantConnectionBroker":
        """Load credentials from mounted secret files, never from ordinary env values."""
        database_url = _read_secret("/run/secrets/broker_database_url")
        jwt_key = _read_secret("/run/secrets/identity_jwt_verification_key")
        signing_key = bytes.fromhex(_read_secret("/run/secrets/tenant_context_signing_key"))
        mapping_path = Path("/app/config/principal_tenant_mapping.json")
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        if not isinstance(mapping, dict) or not mapping:
            raise RuntimeError("principal-to-tenant mapping must be a non-empty JSON object")
        return cls(
            database_url=database_url,
            jwt_verification_key=jwt_key,
            jwt_issuer=_read_secret("/run/secrets/identity_jwt_issuer"),
            jwt_audience=_read_secret("/run/secrets/identity_jwt_audience"),
            jwt_algorithms=("RS256",),
            principal_to_tenant={str(k): str(v) for k, v in mapping.items()},
            signing_key=signing_key,
            signing_key_id="broker-v1",
        )

    def inspect_authenticated_tenant(self, token: str) -> dict[str, Any]:
        identity = self._identity.resolve(token)
        context = sign_tenant_context(
            tenant_id=identity.tenant_id,
            principal_id=identity.principal_id,
            key_id=self._signing_key_id,
            signing_key=self._signing_key,
        )
        values = (
            context.tenant_id,
            context.principal_id,
            str(context.issued_at),
            context.nonce,
            context.key_id,
            context.signature_hex,
        )
        with self._pool.connection() as connection:
            with connection.transaction():
                with connection.cursor() as cursor:
                    for setting, value in zip(_CONTEXT_SETTINGS, values, strict=True):
                        cursor.execute("SELECT set_config(%s, %s, true)", (setting, value))
                    cursor.execute("SELECT public.current_authenticated_tenant_id(), pg_backend_pid()")
                    verified_tenant, backend_pid = cursor.fetchone()
            # The transaction-local GUC values must be gone before this connection
            # can serve another request. The pool reset callback additionally runs
            # RESET ALL on release as defense in depth.
            with connection.transaction():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_setting('app.current_tenant_id', true)")
                    residual_tenant = cursor.fetchone()[0]
        if verified_tenant != identity.tenant_id:
            raise PermissionError("PostgreSQL did not verify the broker-signed tenant context")
        return {
            "principal_id": identity.principal_id,
            "tenant_id": identity.tenant_id,
            "database_verified_tenant_id": verified_tenant,
            "connection_context_cleared": residual_tenant in (None, ""),
            "backend_pid": backend_pid,
        }

    def close(self) -> None:
        if self._owns_pool and not self._closed:
            self._pool.close()
            self._closed = True
