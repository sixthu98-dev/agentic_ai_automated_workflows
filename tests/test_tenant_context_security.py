from __future__ import annotations

import time

import jwt
import pytest

from integrations.security.tenant_context import sign_tenant_context
from integrations.security.tenant_identity import (
    TenantIdentityError,
    TenantIdentityResolver,
)
from scripts.check_sql_safety import _is_dynamic_sql
import ast


def _resolver(mapping=None):
    return TenantIdentityResolver(
        verification_key="test-jwt-secret-at-least-32-bytes",
        issuer="https://identity.example.test",
        audience="agentic-runtime",
        algorithms=("HS256",),
        principal_to_tenant=mapping or {"principal-a": "tenant-a"},
    )


def _token(*, subject="principal-a", issuer="https://identity.example.test", audience="agentic-runtime"):
    now = int(time.time())
    return jwt.encode(
        {"sub": subject, "iss": issuer, "aud": audience, "iat": now, "exp": now + 120},
        "test-jwt-secret-at-least-32-bytes",
        algorithm="HS256",
    )


def test_verified_principal_resolves_only_through_server_side_mapping():
    identity = _resolver().resolve(_token())
    assert identity.principal_id == "principal-a"
    assert identity.tenant_id == "tenant-a"


def test_unmapped_principal_is_denied():
    with pytest.raises(TenantIdentityError):
        _resolver().resolve(_token(subject="unmapped-principal"))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"issuer": "https://attacker.example.test"},
        {"audience": "other-service"},
    ],
)
def test_invalid_issuer_or_audience_fails_closed(kwargs):
    with pytest.raises(TenantIdentityError):
        _resolver().resolve(_token(**kwargs))


def test_missing_token_fails_closed():
    with pytest.raises(TenantIdentityError):
        _resolver().resolve("")


def test_expired_token_fails_closed():
    expired = jwt.encode(
        {
            "sub": "principal-a", "iss": "https://identity.example.test",
            "aud": "agentic-runtime", "iat": int(time.time()) - 300,
            "exp": int(time.time()) - 60,
        },
        "test-jwt-secret-at-least-32-bytes",
        algorithm="HS256",
    )
    with pytest.raises(TenantIdentityError):
        _resolver().resolve(expired)


def test_sql_static_gate_rejects_interpolated_queries_and_allows_literals():
    assert _is_dynamic_sql(ast.parse('f"SELECT * FROM t WHERE id = {value}"', mode="eval").body)
    assert _is_dynamic_sql(ast.parse('"SELECT * FROM t WHERE id = %s" % value', mode="eval").body)
    assert not _is_dynamic_sql(ast.parse('"SELECT * FROM t WHERE id = %s"', mode="eval").body)


def test_signed_context_binds_tenant_principal_and_key_id():
    key = b"k" * 32
    signed = sign_tenant_context(
        tenant_id="tenant-a", principal_id="principal-a", key_id="broker-v1",
        signing_key=key, issued_at=1_800_000_000,
        nonce="123e4567-e89b-42d3-a456-426614174000",
    )
    assert len(signed.signature_hex) == 64
    assert signed.tenant_id == "tenant-a"
    assert signed.principal_id == "principal-a"
    assert signed.key_id == "broker-v1"


def test_signer_rejects_weak_key_and_invalid_key_id():
    with pytest.raises(ValueError):
        sign_tenant_context(
            tenant_id="tenant-a", principal_id="principal-a", key_id="broker-v1",
            signing_key=b"short",
        )
    with pytest.raises(ValueError):
        sign_tenant_context(
            tenant_id="tenant-a", principal_id="principal-a", key_id="bad key",
            signing_key=b"k" * 32,
        )
