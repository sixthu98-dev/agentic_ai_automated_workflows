"""Task-aware, fail-closed IPL model policy."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from ipl.governance import GovernanceDecision


@dataclass(frozen=True)
class TaskAwareModelPolicy:
    allowed_routes: frozenset[tuple[str, str, str]]
    version: str = "model-policy-v2"

    @classmethod
    def from_legacy_routes(
        cls, routes: Iterable[tuple[str, str]], *, version: str = "model-policy-v2"
    ) -> "TaskAwareModelPolicy":
        # Compatibility permits only the historical chat-completion task.
        return cls(frozenset((provider, model, "chat_completion") for provider, model in routes), version)

    def evaluate(self, *, provider: str, model: str, task_type: str) -> GovernanceDecision:
        values = (provider, model, task_type)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            return GovernanceDecision("DENY", "provider, model and task_type must be non-empty strings")
        if (provider, model, task_type) not in self.allowed_routes:
            return GovernanceDecision("DENY", "provider/model/task_type is not allowlisted")
        return GovernanceDecision("ALLOW", "provider/model/task_type is allowlisted")
