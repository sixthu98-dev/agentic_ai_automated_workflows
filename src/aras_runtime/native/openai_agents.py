"""Native OpenAI Agents SDK driver using RunState approvals and a fakeable Model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import GovernedToolBridge, GovernedToolSpec


@dataclass(slots=True)
class OpenAIAgentsExecution:
    spec: GovernedToolSpec
    agent: Any
    model: Any
    context: dict[str, Any]
    result: Any
    interrupted: bool
    state_json: dict[str, Any] | None = None


class OpenAIAgentsDriver:
    """Build a native Agent/Runner pair; no external model call is required for CI."""

    runtime_name = "openai_agents"

    def __init__(self, bridge: GovernedToolBridge, *, calls_per_run: int = 1) -> None:
        try:
            from agents import Agent, Runner  # noqa: F401
            from agents.tool import function_tool  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("Install ARAS native extra: openai-agents==0.27.0") from exc
        if calls_per_run < 0:
            raise ValueError("calls_per_run cannot be negative")
        self.bridge = bridge
        self.calls_per_run = calls_per_run

    def _build(self, spec: GovernedToolSpec, *, calls_per_run: int | None = None) -> tuple[Any, Any, dict[str, Any]]:
        from agents import Agent
        from agents.tool import function_tool
        from agents.run_context import RunContextWrapper
        # function_tool resolves postponed/local annotations using function globals.
        globals()["RunContextWrapper"] = RunContextWrapper

        model = ScriptedAgentsModel(
            tool_name="aras_governed_action",
            tool_arguments={"resource_id": spec.resource_id, **dict(spec.arguments)},
            calls_remaining=self.calls_per_run if calls_per_run is None else calls_per_run,
        )
        context: dict[str, Any] = {
            "tenant_id": spec.request.tenant_id,
            "principal_id": spec.request.principal_id,
            "run_id": spec.request.run_id,
            "policy_context_ref": spec.request.policy_context_ref,
        }

        @function_tool(name_override="aras_governed_action", needs_approval=True)
        async def governed_action(ctx: RunContextWrapper[dict[str, Any]], resource_id: str, action: str) -> dict[str, Any]:
            """Perform one action only after native approval and Gateway authorization."""
            trusted = ctx.context
            if trusted.get("tenant_id") != spec.request.tenant_id or trusted.get("run_id") != spec.request.run_id:
                return {"decision": "DENY", "executed": False, "reason": "TENANT_SCOPE_MISMATCH"}
            if resource_id != spec.resource_id:
                return {"decision": "DENY", "executed": False, "reason": "RESOURCE_SCOPE_MISMATCH"}
            result = await self.bridge.invoke(
                tenant_id=trusted["tenant_id"],
                run_id=trusted["run_id"],
                arguments={"action": action},
            )
            return {
                "decision": result.decision.value,
                "executed": result.executed,
                "receipt_ref": result.receipt_ref,
                "duplicate": result.duplicate,
                "resume_required": result.resume_token is not None,
            }

        agent = Agent(
            name="ARAS Governed Runtime Conformance Agent",
            instructions=(
                "Call aras_governed_action exactly as requested. Do not claim success unless "
                "the tool result says executed=true. Return a compact final status."
            ),
            model=model,
            tools=[governed_action],
        )
        return agent, model, context

    async def start(self, spec: GovernedToolSpec) -> OpenAIAgentsExecution:
        from agents import Runner
        agent, model, context = self._build(spec)
        result = await Runner.run(
            agent,
            f"Execute {spec.tool_name} on resource {spec.resource_id} with action {spec.arguments.get('action', 'update')}",
            context=context,
        )
        interrupted = bool(result.interruptions)
        state_json = result.to_state().to_json() if interrupted else None
        return OpenAIAgentsExecution(spec, agent, model, context, result, interrupted, state_json)

    async def approve(self, execution: OpenAIAgentsExecution, *, approved: bool = True) -> OpenAIAgentsExecution:
        from agents import Runner, RunState
        state_json = execution.state_json or execution.result.to_state().to_json()
        state = await RunState.from_json(execution.agent, state_json, context_override=execution.context)
        interruptions = state.get_interruptions()
        if not interruptions:
            raise RuntimeError("OpenAI Agents SDK has no pending approval to resume")
        for interruption in interruptions:
            if approved:
                state.approve(interruption, always_approve=False)
            else:
                state.reject(interruption, always_reject=False)
        execution.result = await Runner.run(execution.agent, state, context=execution.context)
        execution.interrupted = bool(execution.result.interruptions)
        execution.state_json = execution.result.to_state().to_json() if execution.interrupted else None
        return execution

    async def resume_from_checkpoint(
        self, spec: GovernedToolSpec, state_json: dict[str, Any], *, approved: bool = True
    ) -> OpenAIAgentsExecution:
        """Restore an SDK RunState from trusted server storage in a fresh driver."""
        from agents import Runner
        from agents.run_state import RunState
        agent, model, context = self._build(spec, calls_per_run=0)
        state = await RunState.from_json(agent, state_json, context_override=context)
        pending = state.get_interruptions()
        if not pending:
            raise RuntimeError("OpenAI RunState has no pending approval")
        for interruption in pending:
            if approved:
                state.approve(interruption, always_approve=False)
            else:
                state.reject(interruption, always_reject=False)
        result = await Runner.run(agent, state, context=context)
        interrupted = bool(result.interruptions)
        return OpenAIAgentsExecution(
            spec, agent, model, context, result, interrupted,
            result.to_state().to_json() if interrupted else None,
        )

    async def complete(self, execution: OpenAIAgentsExecution) -> OpenAIAgentsExecution:
        rounds = 0
        while execution.interrupted:
            rounds += 1
            if rounds > 20:
                raise RuntimeError("OpenAI agent exceeded the maximum native approval rounds")
            await self.approve(execution, approved=True)
        return execution


class ScriptedAgentsModel:
    """Factory returning an actual Agents SDK Model implementation with offline responses."""

    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        try:
            from agents.models.interface import Model
        except ImportError as exc:
            raise RuntimeError("OpenAI Agents SDK is not installed") from exc

        class _Model(Model):
            def __init__(self, tool_name: str, tool_arguments: dict[str, Any], calls_remaining: int) -> None:
                self.tool_name = tool_name
                self.tool_arguments = tool_arguments
                self.calls_remaining = calls_remaining

            async def get_response(
                self, system_instructions: str | None, input: Any, model_settings: Any,
                tools: list[Any], output_schema: Any, handoffs: list[Any], tracing: Any,
                *, previous_response_id: str | None = None, conversation_id: str | None = None,
                prompt: Any = None,
            ) -> Any:
                from agents.items import ModelResponse
                from agents.usage import Usage
                from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage
                if self.calls_remaining > 0:
                    self.calls_remaining -= 1
                    item = ResponseFunctionToolCall.model_validate({
                        "id": f"fc_{self.calls_remaining + 1}",
                        "call_id": f"call_{self.calls_remaining + 1}",
                        "name": self.tool_name,
                        "arguments": __import__("json").dumps(self.tool_arguments),
                        "type": "function_call",
                        "status": "completed",
                    })
                    return ModelResponse(output=[item], usage=Usage(), response_id=None)
                final = ResponseOutputMessage.model_validate({
                    "id": "msg_aras_final",
                    "role": "assistant",
                    "status": "completed",
                    "type": "message",
                    "content": [{"type": "output_text", "text": "ARAS native tool workflow completed.", "annotations": []}],
                })
                return ModelResponse(output=[final], usage=Usage(), response_id=None)

            async def stream_response(
                self, system_instructions: str | None, input: Any, model_settings: Any,
                tools: list[Any], output_schema: Any, handoffs: list[Any], tracing: Any,
                *, previous_response_id: str | None, conversation_id: str | None,
                prompt: Any = None,
            ):
                if False:
                    yield None
                raise NotImplementedError("ARAS conformance tests use non-streaming Runner.run")

        return _Model(*args, **kwargs)
