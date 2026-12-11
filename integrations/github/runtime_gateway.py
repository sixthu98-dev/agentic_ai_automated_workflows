"""Fail-closed runtime boundary for governed GitHub operations.

The gateway is deliberately dependency-injected. Production identity, policy,
credential, executor, audit and state adapters must be supplied by the host.
No adapter is silently replaced with a permissive default.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any, Literal, Mapping, Protocol

from ipl.governance import GovernanceDecision


Outcome = Literal["ALLOW", "DENY", "MODIFY", "ESCALATE"]


@dataclass(frozen=True)
class GitHubOperationRequest:
    request_id: str
    actor_identity_ref: str
    owner: str
    repository: str
    repository_id: int
    operation_id: str
    method: str
    path: str
    branch: str
    expected_sha: str | None
    payload: Mapping[str, Any]
    trace_id: str

    def __post_init__(self) -> None:
        required = (
            self.request_id, self.actor_identity_ref, self.owner, self.repository,
            self.operation_id, self.method, self.path, self.branch, self.trace_id,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            raise ValueError("GitHub operation request contains a missing field")
        if isinstance(self.repository_id, bool) or self.repository_id <= 0:
            raise ValueError("repository_id must be a positive integer")
        if "/" in self.owner or "/" in self.repository:
            raise ValueError("owner and repository must be separate identifiers")
        if not isinstance(self.payload, Mapping):
            raise ValueError("payload must be a mapping")
        if self.expected_sha is not None and (
            len(self.expected_sha) != 40
            or any(char not in "0123456789abcdef" for char in self.expected_sha.lower())
        ):
            raise ValueError("expected_sha must be a full Git commit SHA")


@dataclass(frozen=True)
class VerifiedWorkloadIdentity:
    principal: str
    issuer: str
    subject: str
    audience: str
    expires_at_epoch: int
    organization_id: int
    verified: bool


@dataclass(frozen=True)
class GitHubResourceEvidence:
    owner: str
    repository: str
    repository_id: int
    permissions: frozenset[str]
    verified: bool
    source: str
    observed_at_epoch: int


@dataclass(frozen=True)
class OperationApprovalEvidence:
    status: Literal["NOT_REQUIRED", "APPROVED", "PENDING", "REJECTED", "EXPIRED", "UNVERIFIED"]
    request_digest: str | None = None
    approver: str | None = None
    approver_authorized: bool = False
    expires_at_epoch: int | None = None
    approval_id: str | None = None


@dataclass(frozen=True)
class GatewayDecision:
    outcome: Outcome
    reason_code: str
    request_digest: str


@dataclass(frozen=True)
class GatewayExecutionResult:
    outcome: Outcome
    reason_code: str
    request_digest: str
    response: Mapping[str, Any] | None = None
    state_advanced: bool = False


class IdentityVerifier(Protocol):
    def verify(self, request: GitHubOperationRequest) -> VerifiedWorkloadIdentity: ...


class ResourceVerifier(Protocol):
    def verify(
        self, request: GitHubOperationRequest, identity: VerifiedWorkloadIdentity
    ) -> GitHubResourceEvidence: ...


class ApprovalVerifier(Protocol):
    def verify(self, request: GitHubOperationRequest) -> OperationApprovalEvidence: ...


class GitHubOperationPolicy(Protocol):
    def evaluate(
        self, *, request: GitHubOperationRequest,
        identity: VerifiedWorkloadIdentity,
        resource: GitHubResourceEvidence,
        approval: OperationApprovalEvidence,
    ) -> GovernanceDecision: ...


class CredentialResolver(Protocol):
    def resolve(
        self, *, request: GitHubOperationRequest,
        identity: VerifiedWorkloadIdentity,
        resource: GitHubResourceEvidence,
    ) -> Any: ...


class GitHubExecutor(Protocol):
    def execute(
        self, *, request: GitHubOperationRequest, credential: Any
    ) -> Mapping[str, Any]: ...


class ResponseValidator(Protocol):
    def validate(
        self, *, request: GitHubOperationRequest, response: Mapping[str, Any]
    ) -> tuple[bool, str]: ...


class AuditSink(Protocol):
    def append(self, event: Mapping[str, Any]) -> None: ...


class StateRepository(Protocol):
    def advance(self, *, request_id: str, expected_version: int, result: Mapping[str, Any]) -> None: ...


class GatewayDenied(PermissionError):
    pass


def canonical_request_digest(request: GitHubOperationRequest) -> str:
    """Digest the non-secret request envelope using deterministic JSON."""
    body = {
        "request_id": request.request_id,
        "actor_identity_ref": request.actor_identity_ref,
        "owner": request.owner,
        "repository": request.repository,
        "repository_id": request.repository_id,
        "operation_id": request.operation_id,
        "method": request.method.upper(),
        "path": request.path,
        "branch": request.branch,
        "expected_sha": request.expected_sha,
        "payload": request.payload,
        "trace_id": request.trace_id,
    }
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


class DefaultGitHubOperationPolicy:
    """Minimal deterministic policy; enterprise policy is an injected verifier."""

    def __init__(self, *, required_permissions: Mapping[str, frozenset[str]]) -> None:
        self._required_permissions = dict(required_permissions)

    def evaluate(self, *, request, identity, resource, approval) -> GovernanceDecision:
        if not identity.verified or not identity.principal.strip():
            return GovernanceDecision("DENY", "G1_IDENTITY_EVIDENCE_UNVERIFIED")
        if not resource.verified:
            return GovernanceDecision("DENY", "G1_RESOURCE_EVIDENCE_UNVERIFIED")
        if (
            resource.owner.casefold() != request.owner.casefold()
            or resource.repository.casefold() != f"{request.owner}/{request.repository}".casefold()
            or resource.repository_id != request.repository_id
        ):
            return GovernanceDecision("DENY", "G1_RESOURCE_SCOPE_MISMATCH")
        required = self._required_permissions.get(request.operation_id)
        if required is None:
            return GovernanceDecision("DENY", "G1_OPERATION_NOT_REGISTERED")
        if not required.issubset(resource.permissions):
            return GovernanceDecision("DENY", "G1_PERMISSION_INSUFFICIENT")
        if request.method.upper() not in {"GET", "HEAD"} and request.branch.casefold() == "main":
            return GovernanceDecision("DENY", "G1_PROTECTED_BRANCH_WRITE_DENIED")
        if approval.status in {"PENDING", "UNVERIFIED"}:
            return GovernanceDecision("ESCALATE", "G1_IPL_APPROVAL_REQUIRED")
        if approval.status in {"REJECTED", "EXPIRED"}:
            return GovernanceDecision("DENY", "G1_IPL_APPROVAL_INVALID")
        if approval.status == "APPROVED":
            if not approval.approver_authorized or not approval.approval_id:
                return GovernanceDecision("DENY", "G1_IPL_APPROVAL_AUTHORITY_DENIED")
            if approval.request_digest != canonical_request_digest(request):
                return GovernanceDecision("DENY", "G1_IPL_APPROVAL_BINDING_MISMATCH")
        return GovernanceDecision("ALLOW", "G1_GOVERNANCE_DECISION_ALLOW")


class StrictGitHubResponseValidator:
    """Validate response status and immutable repository identity before state."""

    def validate(self, *, request, response) -> tuple[bool, str]:
        if not isinstance(response, Mapping):
            return False, "G1_RESPONSE_SCHEMA_INVALID"
        if response.get("repository_id") != request.repository_id:
            return False, "G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH"
        expected_full_name = f"{request.owner}/{request.repository}"
        if str(response.get("full_name", "")).casefold() != expected_full_name.casefold():
            return False, "G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH"
        status = response.get("status_code")
        if isinstance(status, bool) or not isinstance(status, int) or not 200 <= status < 300:
            return False, "G1_RESPONSE_STATUS_INVALID"
        if request.expected_sha is not None and response.get("head_sha") != request.expected_sha:
            return False, "G1_RESPONSE_SHA_MISMATCH"
        return True, "G1_RESPONSE_VALID"


class GitHubToolGateway:
    """Enforce IPL/Gateway authorization before credentials and external effects."""

    def __init__(
        self, *, identity_verifier: IdentityVerifier,
        resource_verifier: ResourceVerifier, approval_verifier: ApprovalVerifier,
        policy: GitHubOperationPolicy, credential_resolver: CredentialResolver,
        executor: GitHubExecutor, response_validator: ResponseValidator,
        audit_sink: AuditSink, state_repository: StateRepository,
    ) -> None:
        adapters = (
            identity_verifier, resource_verifier, approval_verifier, policy,
            credential_resolver, executor, response_validator, audit_sink,
            state_repository,
        )
        if any(adapter is None for adapter in adapters):
            raise ValueError("all Gateway adapters are mandatory")
        self._identity = identity_verifier
        self._resource = resource_verifier
        self._approval = approval_verifier
        self._policy = policy
        self._credentials = credential_resolver
        self._executor = executor
        self._response_validator = response_validator
        self._audit = audit_sink
        self._state = state_repository

    def execute(self, request: GitHubOperationRequest, *, expected_state_version: int = 0) -> GatewayExecutionResult:
        digest = canonical_request_digest(request)

        def record(outcome: Outcome, reason: str, *, phase: str) -> GatewayExecutionResult:
            event = {
                "request_id": request.request_id, "request_digest": digest,
                "trace_id": request.trace_id, "actor_identity_ref": request.actor_identity_ref,
                "repository_id": request.repository_id, "operation_id": request.operation_id,
                "phase": phase, "outcome": outcome, "reason_code": reason,
            }
            # Audit failure is fail-closed. Never continue to credential/executor.
            self._audit.append(event)
            return GatewayExecutionResult(outcome, reason, digest)

        try:
            identity = self._identity.verify(request)
            if not identity.verified or identity.principal != request.actor_identity_ref:
                return record("DENY", "G1_IDENTITY_EVIDENCE_UNVERIFIED", phase="preflight")
            resource = self._resource.verify(request, identity)
            if not resource.verified:
                return record("DENY", "G1_RESOURCE_EVIDENCE_UNVERIFIED", phase="preflight")
            approval = self._approval.verify(request)
            decision = self._policy.evaluate(
                request=request, identity=identity, resource=resource, approval=approval
            )
            if decision.outcome != "ALLOW":
                return record(
                    decision.outcome, decision.reason, phase="preflight"
                )
            if approval.status == "APPROVED" and (
                approval.request_digest != digest
                or not approval.approver_authorized
                or not approval.approval_id
            ):
                return record("DENY", "G1_IPL_APPROVAL_BINDING_MISMATCH", phase="preflight")

            # Authorization evidence is audited before credential resolution.
            self._audit.append({
                "request_id": request.request_id, "request_digest": digest,
                "trace_id": request.trace_id, "repository_id": request.repository_id,
                "operation_id": request.operation_id, "phase": "authorized",
                "outcome": "ALLOW", "reason_code": decision.reason,
            })
            credential = self._credentials.resolve(
                request=request, identity=identity, resource=resource
            )
            response = self._executor.execute(request=request, credential=credential)
            valid, reason = self._response_validator.validate(
                request=request, response=response
            )
            if not valid:
                self._audit.append({
                    "request_id": request.request_id, "request_digest": digest,
                    "trace_id": request.trace_id, "repository_id": request.repository_id,
                    "operation_id": request.operation_id, "phase": "response_validation",
                    "outcome": "DENY", "reason_code": reason,
                })
                return GatewayExecutionResult("DENY", reason, digest, response, False)

            self._audit.append({
                "request_id": request.request_id, "request_digest": digest,
                "trace_id": request.trace_id, "repository_id": request.repository_id,
                "operation_id": request.operation_id, "phase": "completed",
                "outcome": "ALLOW", "reason_code": "G1_RESPONSE_VALID",
            })
            self._state.advance(
                request_id=request.request_id,
                expected_version=expected_state_version,
                result={"request_digest": digest, "response": dict(response)},
            )
            return GatewayExecutionResult(
                "ALLOW", "G1_RESPONSE_VALID", digest, response, True
            )
        except Exception:
            # Deliberately suppress adapter exception text: it may contain secrets.
            return GatewayExecutionResult(
                "DENY", "G1_GATEWAY_ADAPTER_FAILURE", digest, None, False
            )
