"""Stateful orchestration entrypoint for governed GitHub operations.

This adapter deliberately exposes the Gateway as the only execution path. It
does not hold credentials or expose a direct executor.
"""
from __future__ import annotations

from typing import Any

from integrations.github.runtime_gateway import (
    GatewayExecutionResult,
    GitHubOperationRequest,
    GitHubToolGateway,
)


class GitHubOperationOrchestrator:
    """Route GitHub operation requests through the IPL-enforcing Gateway."""

    def __init__(self, *, gateway: GitHubToolGateway) -> None:
        if gateway is None:
            raise ValueError("a governed GitHub Gateway is required")
        self._gateway = gateway

    def execute(
        self, request: GitHubOperationRequest, *, expected_state_version: int = 0
    ) -> GatewayExecutionResult:
        if isinstance(expected_state_version, bool) or expected_state_version < 0:
            raise ValueError("expected_state_version must be a non-negative integer")
        return self._gateway.execute(
            request, expected_state_version=expected_state_version
        )
