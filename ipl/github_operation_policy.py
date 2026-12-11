"""IPL policy for GitHub operation authorization.

This module evaluates verified identity, resource, permission and approval
evidence. It does not resolve credentials or execute external operations.
"""
from __future__ import annotations

from typing import Any, Mapping

from ipl.governance import GovernanceDecision


class GitHubOperationPolicy:
    """Fail-closed operation policy independent of the execution Gateway."""

    def __init__(self, *, required_permissions: Mapping[str, frozenset[str]]) -> None:
        self._required_permissions = dict(required_permissions)

    def evaluate(
        self, *, request: Any, identity: Any, resource: Any, approval: Any
    ) -> GovernanceDecision:
        if not getattr(identity, "verified", False):
            return GovernanceDecision("DENY", "G1_IDENTITY_EVIDENCE_UNVERIFIED")
        principal = getattr(identity, "principal", None)
        if not isinstance(principal, str) or not principal.strip():
            return GovernanceDecision("DENY", "G1_IDENTITY_EVIDENCE_UNVERIFIED")
        if not getattr(resource, "verified", False):
            return GovernanceDecision("DENY", "G1_RESOURCE_EVIDENCE_UNVERIFIED")
        if (
            str(getattr(resource, "owner", "")).casefold() != request.owner.casefold()
            or str(getattr(resource, "repository", "")).casefold()
            != f"{request.owner}/{request.repository}".casefold()
            or getattr(resource, "repository_id", None) != request.repository_id
        ):
            return GovernanceDecision("DENY", "G1_RESOURCE_SCOPE_MISMATCH")

        required = self._required_permissions.get(request.operation_id)
        if required is None:
            return GovernanceDecision("DENY", "G1_OPERATION_NOT_REGISTERED")
        permissions = getattr(resource, "permissions", None)
        if not isinstance(permissions, frozenset) or not required.issubset(permissions):
            return GovernanceDecision("DENY", "G1_PERMISSION_INSUFFICIENT")

        method = request.method.upper()
        if method not in {"GET", "HEAD"} and request.branch.casefold() == "main":
            return GovernanceDecision("DENY", "G1_PROTECTED_BRANCH_WRITE_DENIED")

        status = getattr(approval, "status", "UNVERIFIED")
        if status in {"PENDING", "UNVERIFIED"}:
            return GovernanceDecision("ESCALATE", "G1_IPL_APPROVAL_REQUIRED")
        if status in {"REJECTED", "EXPIRED"}:
            return GovernanceDecision("DENY", "G1_IPL_APPROVAL_INVALID")
        if status not in {"NOT_REQUIRED", "APPROVED"}:
            return GovernanceDecision("DENY", "G1_IPL_APPROVAL_INVALID")
        if status == "APPROVED" and (
            not getattr(approval, "approver_authorized", False)
            or not getattr(approval, "approval_id", None)
        ):
            return GovernanceDecision("DENY", "G1_IPL_APPROVAL_AUTHORITY_DENIED")

        return GovernanceDecision("ALLOW", "G1_GOVERNANCE_DECISION_ALLOW")
