"""Application service facade for governed tool requests."""

from application.ports import ToolCall, ToolExecutionResult
from application.tool_gateway import ToolGovernanceGateway


class GovernedApplicationService:
    def __init__(self, tool_gateway: ToolGovernanceGateway) -> None:
        self._tool_gateway = tool_gateway

    def execute_tool(self, call: ToolCall) -> ToolExecutionResult:
        return self._tool_gateway.execute(call)
