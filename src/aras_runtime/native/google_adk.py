"""Native Google ADK driver using FunctionTool confirmation and durable sessions."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .common import GovernedToolBridge, GovernedToolSpec


@dataclass(slots=True)
class GoogleADKExecution:
    spec: GovernedToolSpec
    runner: Any
    session_service: Any
    session_id: str
    user_id: str
    events: list[Any]
    interrupted: bool
    app_name: str


class GoogleADKDriver:
    """Bind a native ADK LlmAgent/FunctionTool to the governed tool bridge.

    SQLite DatabaseSessionService is used only for portable CI/recovery tests.
    Production deployments must supply an enterprise-owned BaseSessionService.
    """

    runtime_name = "google_adk"

    def __init__(self, bridge: GovernedToolBridge, *, database_path: str | Path, calls_per_run: int = 1) -> None:
        try:
            from google.adk import runners, sessions, tools  # noqa: F401
            from google.adk.agents import LlmAgent  # noqa: F401
            from google.adk.apps import App, ResumabilityConfig  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("Install ARAS native extra: google-adk[db]==2.16.1") from exc
        if calls_per_run < 0:
            raise ValueError("calls_per_run cannot be negative")
        self.bridge = bridge
        self.database_path = str(database_path)
        self.calls_per_run = calls_per_run

    def _build(self, spec: GovernedToolSpec, *, calls_per_run: int | None = None) -> tuple[Any, Any, str, str, str]:
        from google.adk.apps import App, ResumabilityConfig
        from google.adk.agents import LlmAgent
        from google.adk.runners import Runner
        from google.adk.sessions import DatabaseSessionService
        from google.adk.tools import FunctionTool, ToolContext

        app_name = "aras-native-conformance"
        user_id = f"{spec.request.tenant_id}:{spec.request.principal_id}"
        session_id = spec.request.run_id
        tool_name = "aras_governed_action"

        async def aras_governed_action(resource_id: str, action: str, tool_context: ToolContext) -> dict[str, Any]:
            """Execute a tool only through IPL-governed Tool Governance Gateway."""
            tenant = tool_context.state.get("aras_tenant_id")
            run_id = tool_context.state.get("aras_run_id")
            if tenant != spec.request.tenant_id or run_id != spec.request.run_id:
                return {"decision": "DENY", "executed": False, "reason": "TENANT_SCOPE_MISMATCH"}
            if resource_id != spec.resource_id:
                return {"decision": "DENY", "executed": False, "reason": "RESOURCE_SCOPE_MISMATCH"}
            confirmation = tool_context.tool_confirmation
            if not confirmation or not confirmation.confirmed:
                return {"decision": "DENY", "executed": False, "reason": "HUMAN_APPROVAL_REQUIRED"}
            result = await self.bridge.invoke(
                tenant_id=tenant,
                run_id=run_id,
                arguments={"action": action},
            )
            return {
                "decision": result.decision.value,
                "executed": result.executed,
                "receipt_ref": result.receipt_ref,
                "duplicate": result.duplicate,
                "resume_required": result.resume_token is not None,
            }

        async def before_tool_callback(tool: Any, args: dict[str, Any], tool_context: ToolContext) -> dict[str, Any] | None:
            if getattr(tool, "name", None) != tool_name:
                return {"error": "Tool is not registered in the ARAS governed capability registry."}
            if tool_context.state.get("aras_tenant_id") != spec.request.tenant_id:
                return {"error": "Tenant scope mismatch; execution denied."}
            if tool_context.state.get("aras_run_id") != spec.request.run_id:
                return {"error": "Run scope mismatch; execution denied."}
            return None

        tool = FunctionTool(aras_governed_action, require_confirmation=True)
        model = ScriptedADKModel(
            model="aras-deterministic-model",
            tool_name=tool_name,
            tool_arguments={"resource_id": spec.resource_id, "action": str(spec.arguments.get("action", "update"))},
            calls_remaining=self.calls_per_run if calls_per_run is None else calls_per_run,
        )
        agent = LlmAgent(
            name="aras_governed_agent",
            model=model,
            instruction="Use aras_governed_action for the requested operation. Report tool outcome exactly.",
            tools=[tool],
            before_tool_callback=before_tool_callback,
        )
        app = App(
            name=app_name,
            root_agent=agent,
            resumability_config=ResumabilityConfig(is_resumable=True),
        )
        runner = Runner(
            app=app,
            session_service=DatabaseSessionService(db_url=f"sqlite:///{self.database_path}"),
            auto_create_session=False,
        )
        return runner, agent, app_name, user_id, session_id

    async def start(self, spec: GovernedToolSpec) -> GoogleADKExecution:
        from google.genai import types
        runner, _agent, app_name, user_id, session_id = self._build(spec)
        session_service = runner.session_service
        await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id,
            state={
                "aras_tenant_id": spec.request.tenant_id,
                "aras_run_id": spec.request.run_id,
                "aras_principal_id": spec.request.principal_id,
            },
        )
        message = types.Content(role="user", parts=[types.Part(text=f"Execute {spec.tool_name} on {spec.resource_id}.")])
        events = [event async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message)]
        interrupted = any(getattr(event, "long_running_tool_ids", None) for event in events)
        return GoogleADKExecution(spec, runner, session_service, session_id, user_id, events, interrupted, app_name)

    async def approve(self, execution: GoogleADKExecution, *, approved: bool = True) -> GoogleADKExecution:
        from google.genai import types
        session = await execution.session_service.get_session(
            app_name=execution.app_name,
            user_id=execution.user_id,
            session_id=execution.session_id,
        )
        if session is None:
            raise RuntimeError("ADK session not found in tenant/user scope")
        pending_event = next(
            (event for event in reversed(session.events) if getattr(event, "long_running_tool_ids", None)),
            None,
        )
        if pending_event is None:
            raise RuntimeError("ADK session has no pending confirmation")
        pending_id = next(iter(pending_event.long_running_tool_ids))
        call = next(
            (item for item in pending_event.get_function_calls() if getattr(item, "id", None) == pending_id),
            None,
        )
        if call is None:
            raise RuntimeError("ADK confirmation event is missing its function call")
        response = types.Content(
            role="user",
            parts=[types.Part(function_response=types.FunctionResponse(
                id=pending_id,
                name=call.name,
                response={"confirmed": bool(approved), "payload": {"approval_ref": f"adk:{pending_id}"}},
            ))],
        )
        execution.events = [event async for event in execution.runner.run_async(
            user_id=execution.user_id,
            session_id=execution.session_id,
            invocation_id=pending_event.invocation_id,
            new_message=response,
        )]
        execution.interrupted = any(getattr(event, "long_running_tool_ids", None) for event in execution.events)
        return execution

    async def complete(self, execution: GoogleADKExecution) -> GoogleADKExecution:
        rounds = 0
        while execution.interrupted:
            rounds += 1
            if rounds > 20:
                raise RuntimeError("Google ADK exceeded the maximum native confirmation rounds")
            await self.approve(execution, approved=True)
        return execution

    async def resume_existing(self, spec: GovernedToolSpec, *, approved: bool = True) -> GoogleADKExecution:
        """Rebuild Runner/SessionService and resume a persisted pending invocation."""
        runner, _agent, app_name, user_id, session_id = self._build(spec, calls_per_run=0)
        session_service = runner.session_service
        session = await session_service.get_session(
            app_name=app_name, user_id=user_id, session_id=session_id
        )
        if session is None:
            raise RuntimeError("ADK session not found in tenant/user scope")
        pending = any(getattr(event, "long_running_tool_ids", None) for event in session.events)
        if not pending:
            raise RuntimeError("ADK persisted session has no pending confirmation")
        execution = GoogleADKExecution(
            spec, runner, session_service, session_id, user_id, [], True, app_name
        )
        await self.approve(execution, approved=approved)
        return execution

    async def close(self, execution: GoogleADKExecution) -> None:
        close = getattr(execution.runner, "close", None)
        if callable(close):
            value = close()
            if hasattr(value, "__await__"):
                await value


class ScriptedADKModel:
    """Factory returning an actual ADK BaseLlm with deterministic tool-call output."""

    def __new__(cls, *, model: str, tool_name: str, tool_arguments: dict[str, Any], calls_remaining: int) -> Any:
        try:
            from google.adk.models.base_llm import BaseLlm
        except ImportError as exc:
            raise RuntimeError("Google ADK is not installed") from exc
        from pydantic import PrivateAttr
        from google.adk.models._capabilities import LlmCapabilities

        class _Model(BaseLlm):
            model: str = model
            tool_name: str = tool_name
            tool_arguments: dict[str, Any] = tool_arguments
            calls_remaining: int = calls_remaining
            _emitted: int = PrivateAttr(default=0)

            @property
            def capabilities(self) -> Any:
                return LlmCapabilities(output_schema_and_tools=True)

            async def generate_content_async(self, llm_request: Any, stream: bool = False):
                from google.genai import types
                from google.adk.models.llm_response import LlmResponse
                if self._emitted < self.calls_remaining:
                    self._emitted += 1
                    response = types.Content(
                        role="model",
                        parts=[types.Part(function_call=types.FunctionCall(
                            name=self.tool_name, args=dict(self.tool_arguments)
                        ))],
                    )
                else:
                    response = types.Content(role="model", parts=[types.Part(text="ARAS native workflow completed.")])
                yield LlmResponse(content=response, partial=False, turn_complete=True)

        return _Model(model=model, tool_name=tool_name, tool_arguments=tool_arguments, calls_remaining=calls_remaining)
