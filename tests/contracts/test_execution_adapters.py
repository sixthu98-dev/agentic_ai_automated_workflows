import sqlite3

import pytest

from application.adapters.sqlite_event_store import SQLiteExecutionEventStore
from application.adapters.tool_registry import CallableToolExecutor, StaticAllowlistAuthorizer
from application.ports import ExecutionEvent, ToolCall


pytestmark = pytest.mark.execution_adapter_contract


def test_sqlite_store_satisfies_append_and_scoped_read_contract():
    store = SQLiteExecutionEventStore()
    event = ExecutionEvent(
        event_id="event-1",
        execution_id="exec-1",
        tenant_id="tenant-1",
        trace_id="trace-1",
        tool_name="echo",
        event_type="contract_test",
        outcome="RECORDED",
        occurred_at="2026-12-08T00:00:00+00:00",
        details={"contract": True},
    )

    store.append_event(event)

    assert store.list_for_execution("exec-1", "tenant-1") == (event,)
    assert store.list_for_execution("exec-1", "other-tenant") == ()


def test_allowlist_authorizer_and_callable_executor_satisfy_ports():
    call = ToolCall("exec-2", "tenant-1", "trace-2", "echo", {"value": "ok"})
    authorizer = StaticAllowlistAuthorizer({"echo"})
    executor = CallableToolExecutor({"echo": lambda args: args["value"]})

    decision = authorizer.authorize(call)

    assert decision.outcome.value == "ALLOW"
    assert executor.execute(call, call.arguments) == "ok"


def test_duplicate_event_id_is_rejected_by_persistence_contract():
    store = SQLiteExecutionEventStore()
    event = ExecutionEvent(
        "event-duplicate", "exec-3", "tenant-1", "trace-3", "echo",
        "first", "RECORDED", "2026-12-08T00:00:00+00:00", {},
    )
    store.append_event(event)

    with pytest.raises(sqlite3.IntegrityError):
        store.append_event(event)
