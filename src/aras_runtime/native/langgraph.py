"""Native LangGraph driver with durable interrupt/resume and governed tools."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import GovernedToolBridge, GovernedToolSpec


@dataclass(slots=True)
class LangGraphExecution:
    spec: GovernedToolSpec
    graph: Any
    config: dict[str, Any]
    result: Any
    interrupted: bool


class LangGraphDriver:
    """Bind an ARAS tool spec to an actual LangGraph StateGraph.

    Inject a durable checkpointer (for example AsyncPostgresSaver) for process
    recovery. The in-memory saver default is deliberately development/test only.
    """

    runtime_name = "langgraph"

    def __init__(self, bridge: GovernedToolBridge, *, checkpointer: Any | None = None) -> None:
        try:
            from langgraph.checkpoint.memory import InMemorySaver
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise RuntimeError("Install ARAS native extra: langgraph==1.3.3") from exc
        self.bridge = bridge
        self.checkpointer = checkpointer if checkpointer is not None else InMemorySaver()

    def _build_graph(self, spec: GovernedToolSpec) -> Any:
        from typing_extensions import TypedDict
        from langgraph.graph import END, START, StateGraph
        from langgraph.types import interrupt

        class State(TypedDict, total=False):
            approved: bool
            tool_result: dict[str, Any]
            outcome: str

        async def approval_gate(state: State) -> dict[str, Any]:
            resolution = interrupt({
                "kind": "ARAS_TOOL_APPROVAL",
                "tenant_id": spec.request.tenant_id,
                "run_id": spec.request.run_id,
                "tool_name": spec.tool_name,
                "resource_id": spec.resource_id,
                "arguments": dict(spec.arguments),
                "effect_key": spec.effect_key,
            })
            return {"approved": bool(isinstance(resolution, dict) and resolution.get("approved"))}

        async def governed_tool(state: State) -> dict[str, Any]:
            if not state.get("approved", False):
                return {"outcome": "REJECTED_BY_HUMAN"}
            result = await self.bridge.invoke(
                tenant_id=spec.request.tenant_id,
                run_id=spec.request.run_id,
            )
            return {"tool_result": {
                "decision": result.decision.value,
                "executed": result.executed,
                "receipt_ref": result.receipt_ref,
                "duplicate": result.duplicate,
            }, "outcome": "COMPLETED" if result.executed else result.decision.value}

        builder = StateGraph(State)
        builder.add_node("approval_gate", approval_gate)
        builder.add_node("governed_tool", governed_tool)
        builder.add_edge(START, "approval_gate")
        builder.add_edge("approval_gate", "governed_tool")
        builder.add_edge("governed_tool", END)
        return builder.compile(checkpointer=self.checkpointer)

    async def start(self, spec: GovernedToolSpec) -> LangGraphExecution:
        graph = self._build_graph(spec)
        # Tenant-qualified thread IDs make accidental cross-tenant checkpoint
        # reuse impossible even when application run IDs collide.
        thread_id = f"{spec.request.tenant_id}:{spec.request.run_id}"
        config = {"configurable": {"thread_id": thread_id}}
        result = await graph.ainvoke({"approved": False}, config=config)
        return LangGraphExecution(spec, graph, config, result, bool(result.get("__interrupt__")))

    async def approve(self, execution: LangGraphExecution, *, approved: bool = True) -> LangGraphExecution:
        from langgraph.types import Command
        result = await execution.graph.ainvoke(
            Command(resume={"approved": approved}), config=execution.config
        )
        execution.result = result
        execution.interrupted = bool(result.get("__interrupt__"))
        return execution

    async def resume_existing(self, spec: GovernedToolSpec, *, approved: bool = True) -> LangGraphExecution:
        """Resume a paused graph from the injected durable checkpointer in a new driver instance."""
        from langgraph.types import Command
        graph = self._build_graph(spec)
        config = {"configurable": {"thread_id": f"{spec.request.tenant_id}:{spec.request.run_id}"}}
        result = await graph.ainvoke(Command(resume={"approved": approved}), config=config)
        return LangGraphExecution(spec, graph, config, result, bool(result.get("__interrupt__")))

    async def complete(self, execution: LangGraphExecution) -> LangGraphExecution:
        if execution.interrupted:
            await self.approve(execution, approved=True)
        return execution
