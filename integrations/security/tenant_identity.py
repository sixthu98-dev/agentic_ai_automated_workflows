"""JWT authentication and server-side principal-to-tenant mapping."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import jwt


class TenantIdentityError(ValueError):
    """Raised when an identity token cannot be trusted or mapped."""


@dataclass(frozen=True)
class AuthenticatedTenant:
    principal_id: str
    tenant_id: str
    issuer: str


class TenantIdentityResolver:
    """Verify a JWT and resolve its subject through a trusted server-side map."""

    def __init__(
        self, *, verification_key: str | bytes, issuer: str, audience: str,
        algorithms: tuple[str, ...], principal_to_tenant: Mapping[str, str],
    ) -> None:
        if not verification_key or not issuer or not audience or not algorithms:
            raise ValueError("JWT verification configuration must be complete")
        if not principal_to_tenant:
            raise ValueError("principal-to-tenant mapping must not be empty")
        self._key = verification_key
        self._issuer = issuer
        self._audience = audience
        self._algorithms = list(algorithms)
        self._mapping = dict(principal_to_tenant)

    def resolve(self, token: str) -> AuthenticatedTenant:
        if not isinstance(token, str) or not token.strip():
            raise TenantIdentityError("missing bearer token")
        try:
            claims = jwt.decode(
                token,
                self._key,
                algorithms=self._algorithms,
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError:
            raise TenantIdentityError("token verification failed") from None

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise TenantIdentityError("token subject is invalid")
        tenant_id = self._mapping.get(subject)
        if not tenant_id:
            raise TenantIdentityError("principal has no authorized tenant mapping")
        return AuthenticatedTenant(
            principal_id=subject, tenant_id=tenant_id, issuer=self._issuer,
        )
