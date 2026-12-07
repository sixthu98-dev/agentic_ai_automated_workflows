"""Explicit allowlist and callable-registry adapters for local tool execution."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from application.ports import (
    AuthorizationDecision,
    AuthorizationOutcome,
    ToolCall,
)

ToolFunction = Callable[[Mapping[str, Any]], Any]


class StaticAllowlistAuthorizer:
    """Deterministic local policy adapter; production policy stays external."""

    def __init__(self, allowed_tools: set[str] | frozenset[str]) -> None:
        self._allowed_tools = frozenset(allowed_tools)

    def authorize(self, call: ToolCall) -> AuthorizationDecision:
        if call.tool_name not in self._allowed_tools:
            return AuthorizationDecision(
                AuthorizationOutcome.DENY, "tool_not_in_allowlist"
            )
        return AuthorizationDecision(AuthorizationOutcome.ALLOW, "allowlist_match")


class CallableToolExecutor:
    """Invoke only explicitly registered local callables; no dynamic imports."""

    def __init__(self, tools: Mapping[str, ToolFunction]) -> None:
        if not isinstance(tools, Mapping) or not tools:
            raise ValueError("tools must be a non-empty mapping")
        if any(not isinstance(name, str) or not name.strip() or not callable(fn)
               for name, fn in tools.items()):
            raise ValueError("each tool must have a non-empty name and callable")
        self._tools = dict(tools)

    def execute(self, call: ToolCall, arguments: Mapping[str, Any]) -> Any:
        try:
            tool = self._tools[call.tool_name]
        except KeyError as exc:
            raise LookupError("tool_not_registered") from exc
        return tool(arguments)
