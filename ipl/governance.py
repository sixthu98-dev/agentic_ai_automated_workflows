"""Backward-compatible IPL route policy contract (reconstructed from Run #58)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

DecisionOutcome = Literal["ALLOW", "DENY", "MODIFY", "ESCALATE"]


@dataclass(frozen=True)
class GovernanceDecision:
    outcome: DecisionOutcome
    reason: str

    @property
    def allowed(self) -> bool:
        return self.outcome == "ALLOW"


@dataclass(frozen=True)
class ModelAccessPolicy:
    """Legacy provider/model allowlist; retained for interface compatibility."""

    allowed_routes: frozenset[tuple[str, str]]

    def evaluate(self, *, provider: str, model: str, task_type: str) -> GovernanceDecision:
        values = (provider, model, task_type)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            return GovernanceDecision("DENY", "provider, model and task_type must be non-empty strings")
        if (provider, model) not in self.allowed_routes:
            return GovernanceDecision("DENY", "provider/model route is not allowlisted")
        return GovernanceDecision("ALLOW", "provider/model route is allowlisted")
