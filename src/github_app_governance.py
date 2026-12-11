"""Fail-closed reference runtime for GitHub App authentication and API execution."""
from __future__ import annotations

import calendar
import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Protocol
from urllib.parse import urlparse

import jwt


class GovernanceDenied(PermissionError):
    """Raised when IPL/Gateway does not explicitly authorize an operation."""


class ResponseValidationError(RuntimeError):
    """Raised when GitHub returns an invalid or unexpected response."""


@dataclass(frozen=True)
class AppIdentity:
    app_id: str
    installation_id: str
    private_key_pem: str
    api_base_url: str = "https://api.github.com"

    def __post_init__(self) -> None:
        if not self.app_id.isdigit() or not self.installation_id.isdigit():
            raise ValueError("app_id and installation_id must be numeric identifiers")
        parsed = urlparse(self.api_base_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("api_base_url must be an absolute HTTPS URL")
        if not self.private_key_pem.strip():
            raise ValueError("private_key_pem is required")


@dataclass(frozen=True)
class GovernanceDecision:
    decision: str
    reason: str = ""


@dataclass(frozen=True)
class Operation:
    name: str
    method: str
    url: str
    resource: str
    repository_ids: tuple[int, ...] = ()
    permissions: Mapping[str, str] | None = None


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: Mapping[str, str]
    body: bytes


class IPLPolicy(Protocol):
    def evaluate(self, operation: Operation) -> GovernanceDecision: ...


class Transport(Protocol):
    def send(self, method: str, url: str, headers: Mapping[str, str],
             body: bytes | None = None) -> HttpResponse: ...


class AuditSink(Protocol):
    def append(self, record: Mapping[str, Any]) -> None: ...


class UrllibTransport:
    """Minimal HTTPS transport. Production deployments should add bounded retries and telemetry."""

    def send(self, method: str, url: str, headers: Mapping[str, str],
             body: bytes | None = None) -> HttpResponse:
        request = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return HttpResponse(response.status, dict(response.headers.items()), response.read())
        except urllib.error.HTTPError as exc:
            return HttpResponse(exc.code, dict(exc.headers.items()), exc.read())


class MemoryAuditSink:
    """Test-only audit sink; production must inject durable, access-controlled persistence."""

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def append(self, record: Mapping[str, Any]) -> None:
        self.records.append(dict(record))


class JwtProvider:
    def __init__(self, identity: AppIdentity, clock=time.time) -> None:
        self.identity = identity
        self.clock = clock

    def create(self) -> str:
        now = int(self.clock())
        claims = {"iat": now - 30, "exp": now + 8 * 60, "iss": self.identity.app_id}
        return jwt.encode(claims, self.identity.private_key_pem, algorithm="RS256")


class ResponseValidator:
    @staticmethod
    def json(response: HttpResponse, expected_status: int) -> dict[str, Any]:
        if response.status != expected_status:
            raise ResponseValidationError(f"unexpected GitHub HTTP status: {response.status}")
        content_type = next((v for k, v in response.headers.items()
                             if k.lower() == "content-type"), "")
        if "json" not in content_type.lower():
            raise ResponseValidationError("GitHub response is not JSON")
        try:
            value = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ResponseValidationError("GitHub response contains invalid JSON") from exc
        if not isinstance(value, dict):
            raise ResponseValidationError("GitHub response must be a JSON object")
        return value


class ToolGovernanceGateway:
    """The only network egress path; IPL must explicitly return ALLOW."""

    def __init__(self, policy: IPLPolicy, transport: Transport, audit: AuditSink,
                 clock=time.time) -> None:
        self.policy, self.transport, self.audit, self.clock = policy, transport, audit, clock

    def execute(self, operation: Operation, headers: Mapping[str, str],
                payload: Mapping[str, Any] | None, expected_status: int) -> dict[str, Any]:
        decision = self.policy.evaluate(operation)
        if decision.decision != "ALLOW":
            self.audit.append({
                "timestamp": int(self.clock()), "operation": operation.name,
                "resource": operation.resource, "ipl_decision": decision.decision,
                "gateway_decision": "DENY", "reason": decision.reason,
                "credential_values_persisted": False,
            })
            raise GovernanceDenied(decision.reason or "IPL did not explicitly allow operation")

        body = json.dumps(payload, separators=(",", ":")).encode() if payload is not None else None
        response = self.transport.send(operation.method, operation.url, headers, body)
        digest = hashlib.sha256(response.body).hexdigest()
        try:
            result = ResponseValidator.json(response, expected_status)
        except ResponseValidationError:
            self.audit.append({
                "timestamp": int(self.clock()), "operation": operation.name,
                "resource": operation.resource, "ipl_decision": "ALLOW",
                "gateway_decision": "EXECUTED", "http_status": response.status,
                "validation_status": "FAILED", "response_sha256": digest,
                "credential_values_persisted": False,
            })
            raise
        self.audit.append({
            "timestamp": int(self.clock()), "operation": operation.name,
            "resource": operation.resource, "ipl_decision": "ALLOW",
            "gateway_decision": "EXECUTED", "http_status": response.status,
            "validation_status": "PASSED", "response_sha256": digest,
            "credential_values_persisted": False,
        })
        return result


class InstallationTokenProvider:
    def __init__(self, identity: AppIdentity, jwt_provider: JwtProvider,
                 gateway: ToolGovernanceGateway, clock=time.time) -> None:
        self.identity, self.jwt_provider, self.gateway, self.clock = identity, jwt_provider, gateway, clock
        self._cache: dict[tuple[tuple[int, ...], tuple[tuple[str, str], ...]], tuple[str, float]] = {}

    def get_token(self, repository_ids: tuple[int, ...] = (),
                  permissions: Mapping[str, str] | None = None) -> str:
        normalized_permissions = tuple(sorted((permissions or {}).items()))
        key = (tuple(sorted(set(repository_ids))), normalized_permissions)
        cached = self._cache.get(key)
        if cached and cached[1] > self.clock() + 60:
            return cached[0]

        payload: dict[str, Any] = {}
        if key[0]:
            payload["repository_ids"] = list(key[0])
        if normalized_permissions:
            payload["permissions"] = dict(normalized_permissions)
        url = (f"{self.identity.api_base_url}/app/installations/"
               f"{self.identity.installation_id}/access_tokens")
        operation = Operation("github.installation_token.create", "POST", url,
                              f"installation:{self.identity.installation_id}",
                              key[0], dict(normalized_permissions))
        result = self.gateway.execute(
            operation,
            {"Accept": "application/vnd.github+json",
             "Authorization": f"Bearer {self.jwt_provider.create()}",
             "X-GitHub-Api-Version": "2022-11-28",
             "Content-Type": "application/json"},
            payload, 201,
        )
        token, expires_at = result.get("token"), result.get("expires_at")
        if not isinstance(token, str) or not token or not isinstance(expires_at, str):
            raise ResponseValidationError("installation token response is missing token or expires_at")
        try:
            expiry = calendar.timegm(time.strptime(expires_at, "%Y-%m-%dT%H:%M:%SZ"))
        except ValueError as exc:
            raise ResponseValidationError("installation token expires_at is invalid") from exc
        if expiry <= self.clock() + 60:
            raise ResponseValidationError("installation token is expired or too close to expiry")
        self._cache[key] = (token, expiry)
        return token


class GitHubApiClient:
    def __init__(self, identity: AppIdentity, tokens: InstallationTokenProvider,
                 gateway: ToolGovernanceGateway) -> None:
        self.identity, self.tokens, self.gateway = identity, tokens, gateway

    def request(self, method: str, path: str, operation_name: str,
                repository: str, repository_ids: tuple[int, ...] = (),
                permissions: Mapping[str, str] | None = None,
                payload: Mapping[str, Any] | None = None,
                expected_status: int = 200) -> dict[str, Any]:
        if not path.startswith("/") or ".." in path.split("/"):
            raise ValueError("path must be a safe absolute API path")
        token = self.tokens.get_token(repository_ids, permissions)
        operation = Operation(operation_name, method.upper(),
                              self.identity.api_base_url.rstrip("/") + path,
                              repository, repository_ids, permissions)
        return self.gateway.execute(
            operation,
            {"Accept": "application/vnd.github+json",
             "Authorization": f"Bearer {token}",
             "X-GitHub-Api-Version": "2022-11-28",
             "Content-Type": "application/json"},
            payload, expected_status,
        )
