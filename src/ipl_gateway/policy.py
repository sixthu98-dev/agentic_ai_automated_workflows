"""IPL policy evaluation. Unknown or missing authorization fails closed."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .models import Outcome, PolicyDecision, RiskLevel, ToolRequest


PayloadTransform = Callable[[Mapping[str, Any]], Mapping[str, Any]]


@dataclass(frozen=True)
class PolicyConfig:
    allowed_tools: frozenset[str]
    max_payload_bytes: int = 65_536
    require_approval_for_high_risk: bool = True
    input_transform: PayloadTransform | None = None


class IPLDecisionEngine:
    """Evaluate identity, scope, capability, input, risk and approval boundaries."""

    def __init__(self, config: PolicyConfig) -> None:
        if config.max_payload_bytes <= 0:
            raise ValueError("max_payload_bytes must be positive")
        self._config = config

    @staticmethod
    def _payload_size(payload: Mapping[str, Any]) -> int:
        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        return len(encoded)

    def decide(self, request: ToolRequest) -> PolicyDecision:
        if not request.request_id or not request.identity.subject:
            return PolicyDecision(Outcome.DENY, "missing_request_or_identity")

        if not request.identity.authenticated:
            return PolicyDecision(Outcome.DENY, "identity_not_authenticated")

        if request.tool_name not in self._config.allowed_tools:
            return PolicyDecision(Outcome.DENY, "tool_not_allowlisted")

        if (
            "*" not in request.identity.allowed_resources
            and request.resource not in request.identity.allowed_resources
        ):
            return PolicyDecision(Outcome.DENY, "resource_scope_denied")

        required_permission = f"{request.tool_name}:{request.action}"
        if (
            "*" not in request.identity.permissions
            and required_permission not in request.identity.permissions
        ):
            return PolicyDecision(Outcome.DENY, "capability_not_granted")

        try:
            if self._payload_size(request.payload) > self._config.max_payload_bytes:
                return PolicyDecision(Outcome.DENY, "input_payload_too_large")
        except (TypeError, ValueError):
            return PolicyDecision(Outcome.DENY, "input_payload_not_json_safe")

        if (
            self._config.require_approval_for_high_risk
            and (request.risk is RiskLevel.HIGH or not request.reversible)
            and not request.approval_granted
        ):
            return PolicyDecision(Outcome.ESCALATE, "human_approval_required")

        effective_payload: Mapping[str, Any] = dict(request.payload)
        if self._config.input_transform is not None:
            try:
                transformed = dict(self._config.input_transform(effective_payload))
                self._payload_size(transformed)
            except (TypeError, ValueError):
                return PolicyDecision(Outcome.DENY, "input_transformation_invalid")
            if transformed != dict(request.payload):
                if self._payload_size(transformed) > self._config.max_payload_bytes:
                    return PolicyDecision(Outcome.DENY, "transformed_payload_too_large")
                return PolicyDecision(
                    Outcome.MODIFY,
                    "input_modified_by_policy",
                    transformed,
                )

        return PolicyDecision(Outcome.ALLOW, "policy_checks_passed", effective_payload)
