"""Typed contracts shared by the IPL and tool governance gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Mapping


class Outcome(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    MODIFY = "MODIFY"
    ESCALATE = "ESCALATE"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class Identity:
    subject: str
    authenticated: bool
    allowed_resources: frozenset[str] = frozenset()
    permissions: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ToolRequest:
    request_id: str
    identity: Identity
    tool_name: str
    resource: str
    action: str
    payload: Mapping[str, Any]
    risk: RiskLevel = RiskLevel.LOW
    reversible: bool = True
    approval_granted: bool = False


@dataclass(frozen=True)
class PolicyDecision:
    outcome: Outcome
    reason: str
    effective_payload: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class AuditEvent:
    event_type: str
    request_id: str
    occurred_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    outcome: str | None = None
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GatewayResult:
    status: str
    request_id: str
    decision: PolicyDecision
    result: Any = None
    error: str | None = None
