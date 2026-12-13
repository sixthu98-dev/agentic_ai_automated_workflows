"""Broker-side signed tenant context primitives.

This module belongs in the trusted connection-broker process. Do not expose its
signing key to ordinary application workers or database runtime credentials.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
import uuid
from dataclasses import dataclass


_KEY_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@dataclass(frozen=True)
class SignedTenantContext:
    tenant_id: str
    principal_id: str
    issued_at: int
    nonce: str
    key_id: str
    signature_hex: str


def _payload(*, tenant_id: str, principal_id: str, issued_at: int, nonce: str, key_id: str) -> bytes:
    values = {
        "issued_at": issued_at,
        "key_id": key_id,
        "nonce": nonce,
        "principal_id": principal_id,
        "tenant_id": tenant_id,
        "version": 1,
    }
    return json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sign_tenant_context(
    *, tenant_id: str, principal_id: str, key_id: str, signing_key: bytes,
    issued_at: int | None = None, nonce: str | None = None,
) -> SignedTenantContext:
    """Sign a context only after the broker has authenticated and mapped the principal."""
    if not tenant_id.strip() or not principal_id.strip():
        raise ValueError("tenant_id and principal_id are required")
    if not _KEY_ID_RE.fullmatch(key_id):
        raise ValueError("invalid signing key id")
    if not isinstance(signing_key, bytes) or len(signing_key) < 32:
        raise ValueError("tenant context signing key must contain at least 256 bits")
    timestamp = int(time.time()) if issued_at is None else issued_at
    nonce_value = nonce or str(uuid.uuid4())
    if not isinstance(timestamp, int) or timestamp < 0:
        raise ValueError("issued_at must be a non-negative integer")
    try:
        uuid.UUID(nonce_value)
    except (ValueError, TypeError, AttributeError):
        raise ValueError("nonce must be a UUID") from None
    message = _payload(
        tenant_id=tenant_id, principal_id=principal_id, issued_at=timestamp,
        nonce=nonce_value, key_id=key_id,
    )
    signature = hmac.new(signing_key, message, hashlib.sha256).hexdigest()
    return SignedTenantContext(
        tenant_id=tenant_id, principal_id=principal_id, issued_at=timestamp,
        nonce=nonce_value, key_id=key_id, signature_hex=signature,
    )
