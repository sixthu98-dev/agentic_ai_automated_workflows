"""Shared, fail-closed tool bridge used by every native framework driver."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from ..adapter import GovernedRuntimeAdapter
from ..contracts import RuntimeRequest, ToolExecutionResult
from ..errors import RunNotFound


@dataclass(frozen=True, slots=True)
class GovernedToolSpec:
    request: RuntimeRequest
    tool_name: str
    resource_id: str
    arguments: Mapping[str, Any]
    effect_key: str

    def __post_init__(self) -> None:
        for name in ("tool_name", "resource_id", "effect_key"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.arguments, Mapping):
            raise TypeError("arguments must be a mapping")


class GovernedToolBridge:
    """Only supported route from a framework tool to an external side effect.

    Framework callbacks receive this bridge, never the underlying effect store or
    a raw external connector. The authoritative tenant/principal/run scope is
    captured from the trusted application request and re-checked on each call.
    """

    def __init__(self, adapter: GovernedRuntimeAdapter, spec: GovernedToolSpec) -> None:
        self.adapter = adapter
        self.spec = spec

    async def invoke(
        self,
        *,
        tenant_id: str,
        run_id: str,
        arguments: Mapping[str, Any] | None = None,
        effect_key: str | None = None,
    ) -> ToolExecutionResult:
        if tenant_id != self.spec.request.tenant_id or run_id != self.spec.request.run_id:
            # Avoid disclosing whether another tenant owns this run.
            raise RunNotFound("run not found in tenant scope")
        return await self.adapter.invoke_tool(
            tenant_id=self.spec.request.tenant_id,
            run_id=self.spec.request.run_id,
            tool_name=self.spec.tool_name,
            resource_id=self.spec.resource_id,
            arguments=dict(arguments if arguments is not None else self.spec.arguments),
            effect_key=effect_key or self.spec.effect_key,
        )

    def invoke_sync_not_supported(self) -> None:
        raise RuntimeError("Side-effecting framework tools must use the async governed bridge")


def tool_result_dict(result: ToolExecutionResult) -> dict[str, Any]:
    """Convert an adapter result into safe JSON-compatible model output."""
    return {
        "decision": result.decision.value,
        "executed": result.executed,
        "receipt_ref": result.receipt_ref,
        "duplicate": result.duplicate,
        "resume_required": result.resume_token is not None,
    }
