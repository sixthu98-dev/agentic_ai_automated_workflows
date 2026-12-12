"""Deterministic Gate 1 policy evaluation (G1-M01..M04 and G1-C01).

Trust boundary:
* Evidence objects are inputs from independently governed adapters.
* This module validates evidence shape, binding, freshness and policy.
* It never discovers live Enterprise settings, resolves secret material,
  calls GitHub, or makes a system-wide IPL decision.
* A result of ALLOW means only that the supplied Gate 1 evidence passed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from typing import Literal, Mapping


Outcome = Literal["ALLOW", "DENY", "ESCALATE"]
CredentialType = Literal["fine_grained_pat", "classic_pat", "github_app_installation"]
_PAT_TYPES = frozenset({"fine_grained_pat", "classic_pat"})
_CREDENTIAL_TYPES = _PAT_TYPES | {"github_app_installation"}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class Gate1Request:
    request_id: str
    principal_ref: str
    credential_type: CredentialType
    owner: str
    repository: str
    repository_id: int
    operation_id: str
    required_permissions: frozenset[str]
    request_digest: str
    trace_id: str
    is_public_resource: bool = False

    def __post_init__(self) -> None:
        for name in ("request_id", "principal_ref", "owner", "repository",
                     "operation_id", "trace_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} is required")
        if "/" in self.owner or "/" in self.repository:
            raise ValueError("owner and repository must be separate identifiers")
        if isinstance(self.repository_id, bool) or not isinstance(self.repository_id, int) or self.repository_id <= 0:
            raise ValueError("repository_id must be a positive integer")
        if self.credential_type not in _CREDENTIAL_TYPES:
            raise ValueError("unsupported credential type")
        if not isinstance(self.required_permissions, frozenset):
            raise ValueError("required_permissions must be a frozenset")
        if not _SHA256.fullmatch(self.request_digest):
            raise ValueError("request_digest must be lowercase SHA-256")


@dataclass(frozen=True)
class PrincipalEvidence:
    verified: bool
    principal_ref: str
    subject: str
    issuer: str
    audience: str
    expires_at: datetime
    github_login: str
    actor_kind: Literal["user", "app"]
    observed_at: datetime


@dataclass(frozen=True)
class EnterprisePatPolicyEvidence:
    verified: bool
    fine_grained_access: Literal["ALLOW_ORGS_CONFIGURE", "RESTRICT", "ALLOW", "UNKNOWN"]
    classic_access: Literal["ALLOW_ORGS_CONFIGURE", "RESTRICT", "ALLOW", "UNKNOWN"]
    organization_access: Literal["ALLOW", "RESTRICT", "UNKNOWN"]
    fine_grained_approval: Literal[
        "ALLOW_ORGS_TO_CONFIGURE", "REQUIRE_APPROVAL", "DISABLE_APPROVAL", "UNKNOWN"
    ] = "UNKNOWN"
    organization_approval: Literal[
        "REQUIRE_ADMIN_APPROVAL", "DO_NOT_REQUIRE_APPROVAL", "UNKNOWN"
    ] = "UNKNOWN"
    observed_at: datetime | None = None


@dataclass(frozen=True)
class CredentialEvidence:
    verified: bool
    credential_type: str
    principal_ref: str
    owner: str
    repository: str
    repository_id: int
    permissions: frozenset[str]
    credential_fingerprint: str
    observed_at: datetime
    expires_at: datetime | None
    installation_repositories: frozenset[int] = frozenset()
    created_at: datetime | None = None


@dataclass(frozen=True)
class ApprovalEvidence:
    github_pat_status: Literal["APPROVED", "PENDING", "NOT_REQUIRED", "NOT_APPLICABLE", "UNVERIFIED"]
    ipl_status: Literal["APPROVED", "PENDING", "NOT_REQUIRED", "REJECTED", "EXPIRED", "UNVERIFIED"]
    request_digest: str | None = None
    approver_ref: str | None = None
    approver_authorized: bool = False
    approval_id: str | None = None
    expires_at: datetime | None = None
    replayed: bool = False


@dataclass(frozen=True)
class Gate1Decision:
    outcome: Outcome
    reason_code: str
    module_id: str
    policy_version: str
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Gate1Policy:
    version: str
    allowed_pat_types: frozenset[str] = frozenset({"fine_grained_pat"})
    prohibited_pat_permissions: frozenset[str] = frozenset({"administration:write"})
    max_pat_age_days: int = 366
    near_expiry_warning_days: int = 7
    approval_gated_operations: frozenset[str] = frozenset()
    expected_issuer: str = "configured-by-host"
    expected_audience: str = "github-governance-gateway"
    max_evidence_age_seconds: int = 86400

    def __post_init__(self) -> None:
        if not self.version.strip():
            raise ValueError("policy version is required")
        if self.max_pat_age_days <= 0 or self.near_expiry_warning_days < 0:
            raise ValueError("invalid credential lifecycle policy")
        if self.max_evidence_age_seconds <= 0:
            raise ValueError("max_evidence_age_seconds must be positive")


class Gate1Evaluator:
    """Evaluate Gate 1 controls in canonical order; no side effects."""

    def __init__(self, policy: Gate1Policy, *, clock=lambda: datetime.now(timezone.utc)):
        self.policy = policy
        self.clock = clock

    def _deny(self, module: str, reason: str) -> Gate1Decision:
        return Gate1Decision("DENY", reason, module, self.policy.version)

    def _allow(self, module: str, reason: str, *refs: str) -> Gate1Decision:
        return Gate1Decision("ALLOW", reason, module, self.policy.version, tuple(refs))

    def evaluate(
        self,
        request: Gate1Request,
        *,
        principal: PrincipalEvidence,
        credential: CredentialEvidence,
        enterprise_pat_policy: EnterprisePatPolicyEvidence | None = None,
        approval: ApprovalEvidence | None = None,
    ) -> tuple[Gate1Decision, ...]:
        now = self.clock()
        if now.tzinfo is None:
            raise ValueError("clock must return timezone-aware datetime")
        decisions: list[Gate1Decision] = []

        # G1-M01 — trusted identity; caller-supplied principal refs are not authority.
        if (
            not principal.verified
            or not principal.subject.strip()
            or not principal.github_login.strip()
            or principal.principal_ref != request.principal_ref
            or principal.issuer != self.policy.expected_issuer
            or principal.audience != self.policy.expected_audience
            or principal.expires_at.tzinfo is None
            or principal.observed_at.tzinfo is None
            or principal.expires_at <= now
            or principal.observed_at > now
            or (now - principal.observed_at).total_seconds() > self.policy.max_evidence_age_seconds
            or (request.credential_type == "github_app_installation" and principal.actor_kind != "app")
            or (request.credential_type in _PAT_TYPES and principal.actor_kind != "user")
        ):
            return (self._deny("G1-M01", "G1_IDENTITY_EVIDENCE_UNVERIFIED"),)
        decisions.append(self._allow("G1-M01", "G1_IDENTITY_VERIFIED", principal.github_login))

        # G1-M02 — PAT-only Enterprise policy and IPL PAT restrictions.
        if request.credential_type in _PAT_TYPES:
            if request.credential_type not in self.policy.allowed_pat_types:
                return tuple(decisions + [self._deny("G1-M02", "G1_IPL_PAT_TYPE_BLOCKED")])
            if not credential.permissions or credential.permissions & self.policy.prohibited_pat_permissions:
                return tuple(decisions + [self._deny("G1-M02", "G1_IPL_PAT_PERMISSION_EXCESS")])
            if enterprise_pat_policy is None or not enterprise_pat_policy.verified:
                return tuple(decisions + [self._deny("G1-M02", "G1_GHE_PAT_POLICY_UNVERIFIED")])
            mode = (enterprise_pat_policy.fine_grained_access
                    if request.credential_type == "fine_grained_pat"
                    else enterprise_pat_policy.classic_access)
            if (
                enterprise_pat_policy.observed_at is None
                or enterprise_pat_policy.observed_at.tzinfo is None
                or enterprise_pat_policy.observed_at > now
                or (now - enterprise_pat_policy.observed_at).total_seconds()
                   > self.policy.max_evidence_age_seconds
                or mode == "UNKNOWN"
            ):
                return tuple(decisions + [self._deny("G1-M02", "G1_GHE_PAT_POLICY_UNVERIFIED")])
            public_read_exception = (
                request.is_public_resource
                and request.required_permissions == frozenset({"contents:read"})
            )
            if mode == "RESTRICT" and not public_read_exception:
                return tuple(decisions + [self._deny("G1-M02", "G1_GHE_PAT_ACCESS_RESTRICTED")])
            if mode == "ALLOW_ORGS_CONFIGURE" and enterprise_pat_policy.organization_access != "ALLOW":
                if not public_read_exception:
                    return tuple(decisions + [self._deny("G1-M02", "G1_GHE_PAT_ORG_POLICY_RESTRICTED")])
            if not request.required_permissions.issubset(credential.permissions):
                return tuple(decisions + [self._deny("G1-M02", "G1_IPL_PAT_PERMISSION_EXCESS")])
            decisions.append(self._allow("G1-M02", "G1_GHE_PAT_POLICY_ALLOWED"))

        # G1-C01 — credential/principal/exact resource/permission binding.
        if (
            not credential.verified
            or credential.credential_type != request.credential_type
            or credential.principal_ref != principal.principal_ref
            or credential.owner.casefold() != request.owner.casefold()
            or credential.repository.casefold() != f"{request.owner}/{request.repository}".casefold()
            or credential.repository_id != request.repository_id
            or not request.required_permissions.issubset(credential.permissions)
            or credential.observed_at.tzinfo is None
            or credential.observed_at > now
            or (now - credential.observed_at).total_seconds() > self.policy.max_evidence_age_seconds
            or (request.credential_type == "github_app_installation"
                and request.repository_id not in credential.installation_repositories)
            or not re.fullmatch(r"[0-9a-f]{16,128}", credential.credential_fingerprint)
        ):
            return tuple(decisions + [self._deny("G1-C01", "G1_RESOURCE_SCOPE_MISMATCH")])
        decisions.append(self._allow("G1-C01", "G1_CREDENTIAL_RESOURCE_SCOPE_BOUND",
                                     credential.credential_fingerprint))

        # G1-M03 — PAT lifecycle; App-token expires_at is type-specific.
        if request.credential_type == "fine_grained_pat" and credential.expires_at is None:
            return tuple(decisions + [self._deny("G1-M03", "G1_PAT_LIFECYCLE_EXPIRY_MISSING")])
        if request.credential_type == "github_app_installation" and credential.expires_at is None:
            return tuple(decisions + [self._deny("G1-M03", "G1_APP_TOKEN_EXPIRY_MISSING")])
        if credential.expires_at is not None:
            if credential.expires_at.tzinfo is None:
                return tuple(decisions + [self._deny("G1-M03", "G1_PAT_LIFECYCLE_EXPIRY_INVALID")])
            if credential.expires_at <= now:
                return tuple(decisions + [self._deny(
                    "G1-M03", "G1_PAT_LIFECYCLE_EXPIRED"
                    if request.credential_type in _PAT_TYPES else "G1_APP_TOKEN_EXPIRED"
                )])
        if request.credential_type == "fine_grained_pat":
            if credential.created_at is None or credential.created_at.tzinfo is None or credential.created_at > now:
                return tuple(decisions + [self._deny("G1-M03", "G1_PAT_LIFECYCLE_CREATION_EVIDENCE_INVALID")])
            lifetime_days = (credential.expires_at - credential.created_at).total_seconds() / 86400
            if lifetime_days > self.policy.max_pat_age_days:
                return tuple(decisions + [self._deny("G1-M03", "G1_PAT_LIFECYCLE_MAX_AGE_EXCEEDED")])
            remaining_days = (credential.expires_at - now).total_seconds() / 86400
            if remaining_days < self.policy.near_expiry_warning_days:
                decisions.append(self._allow("G1-M03", "G1_PAT_LIFECYCLE_NEAR_EXPIRY_WARNING"))
            else:
                decisions.append(self._allow("G1-M03", "G1_PAT_LIFECYCLE_VALID"))
        elif request.credential_type == "classic_pat":
            decisions.append(self._allow("G1-M03", "G1_CLASSIC_PAT_LIFECYCLE_VALID"))
        else:
            decisions.append(self._allow("G1-M03", "G1_APP_TOKEN_LIFECYCLE_VALID"))

        # G1-M04 — Enterprise PAT approval and IPL operation approval are independent.
        if request.credential_type == "fine_grained_pat":
            if enterprise_pat_policy is None:
                return tuple(decisions + [self._deny("G1-M04", "G1_GHE_APPROVAL_UNVERIFIED")])
            mode = enterprise_pat_policy.fine_grained_approval
            if mode == "UNKNOWN":
                return tuple(decisions + [self._deny("G1-M04", "G1_GHE_APPROVAL_UNVERIFIED")])
            if mode == "ALLOW_ORGS_TO_CONFIGURE" and enterprise_pat_policy.organization_approval == "UNKNOWN":
                return tuple(decisions + [self._deny("G1-M04", "G1_GHE_APPROVAL_UNVERIFIED")])
            public_read_exception = (
                request.is_public_resource
                and request.required_permissions == frozenset({"contents:read"})
            )
            required = not public_read_exception and (
                mode == "REQUIRE_APPROVAL"
                or (mode == "ALLOW_ORGS_TO_CONFIGURE"
                    and enterprise_pat_policy.organization_approval == "REQUIRE_ADMIN_APPROVAL")
            )
            if required and approval is not None and approval.github_pat_status != "APPROVED":
                return tuple(decisions + [self._deny("G1-M04", "G1_GHE_APPROVAL_PENDING")])
            if required and approval is None:
                return tuple(decisions + [self._deny("G1-M04", "G1_GHE_APPROVAL_UNVERIFIED")])

        if request.operation_id in self.policy.approval_gated_operations:
            if approval is None or approval.ipl_status in {"PENDING", "UNVERIFIED"}:
                return tuple(decisions + [Gate1Decision(
                    "ESCALATE", "G1_IPL_APPROVAL_REQUIRED", "G1-M04", self.policy.version
                )])
            if (
                approval.ipl_status != "APPROVED"
                or approval.request_digest != request.request_digest
                or not approval.approver_ref
                or not approval.approver_authorized
                or not approval.approval_id
                or approval.replayed
                or approval.expires_at is None
                or approval.expires_at.tzinfo is None
                or approval.expires_at <= now
            ):
                return tuple(decisions + [self._deny("G1-M04", "G1_IPL_APPROVAL_INVALID")])
        decisions.append(self._allow("G1-M04", "G1_APPROVAL_GOVERNANCE_VALID"))
        return tuple(decisions)


def canonical_request_digest(payload: Mapping[str, object]) -> str:
    """Stable SHA-256 digest for a non-secret canonical request envelope."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False)
    return sha256(encoded.encode("utf-8")).hexdigest()
