import pytest

from application.adapters.sqlite_event_store import SQLiteExecutionEventStore
from application.adapters.tool_registry import CallableToolExecutor, StaticAllowlistAuthorizer
from application.ports import ToolCall
from application.tool_gateway import AuditPersistenceError, ToolGovernanceGateway


pytestmark = pytest.mark.fault_injection


def make_call():
    return ToolCall("exec-fault", "tenant-fault", "trace-fault", "echo", {"x": 1})


def test_tool_failure_is_recorded_without_exposing_exception_message():
    store = SQLiteExecutionEventStore()

    def fail(_args):
        raise RuntimeError("credential=must-not-be-recorded")

    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}), CallableToolExecutor({"echo": fail}), store
    )
    result = gateway.execute(make_call())

    assert result.status == "failed"
    assert result.error_code == "tool_execution_failed"
    events = store.list_for_execution("exec-fault", "tenant-fault")
    assert events[-1].details["error_type"] == "RuntimeError"
    assert "credential" not in repr(events[-1].details)


def test_audit_failure_after_external_execution_is_indeterminate_and_not_retried():
    class FailSecondAppend:
        def __init__(self):
            self.calls = 0

        def append_event(self, _event):
            self.calls += 1
            if self.calls == 2:
                raise OSError("disk full")

    executed = []
    store = FailSecondAppend()
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda args: executed.append(dict(args)) or {"ok": True}}),
        store,
    )

    with pytest.raises(AuditPersistenceError, match="may be indeterminate") as exc_info:
        gateway.execute(make_call())

    assert exc_info.value.execution_id == "exec-fault"
    assert exc_info.value.execution_attempted is True
    assert len(executed) == 1
    assert store.calls == 2


def test_telemetry_outage_does_not_repeat_or_block_successful_tool_execution():
    class BrokenTelemetry:
        def emit(self, _event):
            raise OSError("telemetry backend unavailable")

    store = SQLiteExecutionEventStore()
    executed = []
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda args: executed.append(args) or {"ok": True}}),
        store,
        telemetry=BrokenTelemetry(),
    )

    result = gateway.execute(make_call())

    assert result.status == "succeeded"
    assert len(executed) == 1
    assert len(store.list_for_execution("exec-fault", "tenant-fault")) == 2
