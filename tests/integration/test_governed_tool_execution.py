import logging

import pytest

from application.adapters.sqlite_event_store import SQLiteExecutionEventStore
from application.adapters.telemetry import LoggingTelemetrySink
from application.adapters.tool_registry import CallableToolExecutor, StaticAllowlistAuthorizer
from application.ports import ToolCall
from application.service import GovernedApplicationService
from application.tool_gateway import ToolGovernanceGateway


pytestmark = pytest.mark.application_integration


def test_application_service_integrates_policy_tool_executor_sqlite_and_telemetry(caplog):
    store = SQLiteExecutionEventStore()
    executor = CallableToolExecutor({"sum": lambda args: {"total": args["a"] + args["b"]}})
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"sum"}),
        executor,
        store,
        LoggingTelemetrySink(logging.getLogger("test.tool.telemetry")),
    )
    service = GovernedApplicationService(gateway)

    with caplog.at_level(logging.INFO, logger="test.tool.telemetry"):
        result = service.execute_tool(
            ToolCall(
                execution_id="exec-integration-1",
                tenant_id="tenant-integration-1",
                trace_id="trace-integration-1",
                tool_name="sum",
                arguments={"a": 19, "b": 23},
            )
        )

    assert result.status == "succeeded"
    assert result.value == {"total": 42}
    events = store.list_for_execution("exec-integration-1", "tenant-integration-1")
    assert [event.outcome for event in events] == ["ALLOW", "SUCCESS"]
    assert all(event.trace_id == "trace-integration-1" for event in events)
    assert "exec-integration-1" in caplog.text


def test_sqlite_adapter_scopes_reads_by_tenant():
    store = SQLiteExecutionEventStore()
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda _args: {"ok": True}}),
        store,
    )
    gateway.execute(
        ToolCall("exec-shared", "tenant-a", "trace-a", "echo", {})
    )

    assert store.list_for_execution("exec-shared", "tenant-a")
    assert store.list_for_execution("exec-shared", "tenant-b") == ()
