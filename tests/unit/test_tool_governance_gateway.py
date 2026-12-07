import pytest

from application.adapters.sqlite_event_store import SQLiteExecutionEventStore
from application.adapters.tool_registry import CallableToolExecutor, StaticAllowlistAuthorizer
from application.ports import (
    AuthorizationDecision,
    AuthorizationOutcome,
    ToolCall,
)
from application.tool_gateway import AuditPersistenceError, ToolGovernanceGateway


pytestmark = pytest.mark.tool_execution_contract


def call(tool_name="echo", arguments=None):
    return ToolCall(
        execution_id="exec-1",
        tenant_id="tenant-1",
        trace_id="trace-1",
        tool_name=tool_name,
        arguments=arguments if arguments is not None else {"value": "ok"},
    )


def test_allow_authorize_execute_and_persist_audit_events():
    store = SQLiteExecutionEventStore()
    invoked = []
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda args: invoked.append(dict(args)) or {"echo": args["value"]}}),
        store,
    )

    result = gateway.execute(call())

    assert result.status == "succeeded"
    assert result.executed is True
    assert result.value == {"echo": "ok"}
    assert invoked == [{"value": "ok"}]
    events = store.list_for_execution("exec-1", "tenant-1")
    assert [event.event_type for event in events] == [
        "tool_authorized", "tool_execution_succeeded"
    ]
    assert events[-1].details["result_sha256"]


def test_deny_never_invokes_executor_and_persists_decision():
    store = SQLiteExecutionEventStore()
    invoked = []
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer(set()),
        CallableToolExecutor({"echo": lambda args: invoked.append(args)}),
        store,
    )

    result = gateway.execute(call())

    assert result.status == "denied"
    assert result.executed is False
    assert invoked == []
    events = store.list_for_execution("exec-1", "tenant-1")
    assert len(events) == 1
    assert events[0].outcome == "DENY"


def test_modify_executes_only_policy_supplied_arguments():
    class Modifier:
        def authorize(self, _call):
            return AuthorizationDecision(
                AuthorizationOutcome.MODIFY,
                "redacted_by_policy",
                {"value": "sanitized"},
            )

    store = SQLiteExecutionEventStore()
    seen = []
    gateway = ToolGovernanceGateway(
        Modifier(),
        CallableToolExecutor({"echo": lambda args: seen.append(dict(args)) or args}),
        store,
    )

    result = gateway.execute(call(arguments={"value": "raw"}))

    assert result.status == "succeeded"
    assert seen == [{"value": "sanitized"}]


def test_escalate_does_not_invoke_executor():
    class Escalator:
        def authorize(self, _call):
            return AuthorizationDecision(AuthorizationOutcome.ESCALATE, "approval_required")

    store = SQLiteExecutionEventStore()
    invoked = []
    gateway = ToolGovernanceGateway(
        Escalator(), CallableToolExecutor({"echo": lambda args: invoked.append(args)}), store
    )

    result = gateway.execute(call())

    assert result.status == "escalated"
    assert result.executed is False
    assert invoked == []


def test_authorizer_exception_fails_closed():
    class BrokenAuthorizer:
        def authorize(self, _call):
            raise RuntimeError("secret detail must not leak")

    store = SQLiteExecutionEventStore()
    invoked = []
    gateway = ToolGovernanceGateway(
        BrokenAuthorizer(), CallableToolExecutor({"echo": lambda args: invoked.append(args)}), store
    )

    result = gateway.execute(call())

    assert result.status == "denied"
    assert result.error_code == "authorization_service_error"
    assert invoked == []
    assert store.list_for_execution("exec-1", "tenant-1")[0].event_type == "authorization_failed"


def test_non_json_tool_result_is_rejected_and_audited():
    store = SQLiteExecutionEventStore()
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda _args: object()}),
        store,
    )

    result = gateway.execute(call())

    assert result.status == "failed"
    assert result.executed is True
    assert result.error_code == "tool_result_validation_failed"
    assert store.list_for_execution("exec-1", "tenant-1")[-1].event_type == "tool_execution_failed"


def test_invalid_call_is_rejected_before_authorization():
    class MustNotAuthorize:
        def authorize(self, _call):
            pytest.fail("invalid call reached authorizer")

    gateway = ToolGovernanceGateway(MustNotAuthorize(), object(), SQLiteExecutionEventStore())
    with pytest.raises(ValueError, match="trace_id"):
        gateway.execute(ToolCall("exec-1", "tenant-1", " ", "echo", {}))


def test_audit_write_failure_before_execution_blocks_tool_call():
    class BrokenStore:
        def append_event(self, _event):
            raise OSError("database unavailable")

    invoked = []
    gateway = ToolGovernanceGateway(
        StaticAllowlistAuthorizer({"echo"}),
        CallableToolExecutor({"echo": lambda args: invoked.append(args)}),
        BrokenStore(),
    )

    with pytest.raises(AuditPersistenceError):
        gateway.execute(call())
    assert invoked == []


def test_authorizer_mutation_cannot_change_arguments_after_authorization():
    class MutatingAuthorizer:
        def authorize(self, authorized_call):
            authorized_call.arguments["value"] = "mutated-after-check"
            return AuthorizationDecision(AuthorizationOutcome.ALLOW, "policy_checked")

    store = SQLiteExecutionEventStore()
    seen = []
    gateway = ToolGovernanceGateway(
        MutatingAuthorizer(),
        CallableToolExecutor({"echo": lambda args: seen.append(dict(args)) or args}),
        store,
    )

    result = gateway.execute(call(arguments={"value": "original"}))

    assert result.status == "succeeded"
    assert seen == [{"value": "original"}]


def test_non_json_arguments_are_rejected_before_authorization():
    class MustNotAuthorize:
        def authorize(self, _call):
            pytest.fail("non-JSON arguments reached authorization")

    gateway = ToolGovernanceGateway(
        MustNotAuthorize(), CallableToolExecutor({"echo": lambda args: args}),
        SQLiteExecutionEventStore(),
    )

    with pytest.raises(ValueError):
        gateway.execute(call(arguments={"unsafe": float("nan")}))


def test_invalid_modified_arguments_are_denied_without_execution():
    class InvalidModifier:
        def authorize(self, _call):
            return AuthorizationDecision(
                AuthorizationOutcome.MODIFY, "invalid_rewrite", {"unsafe": object()}
            )

    store = SQLiteExecutionEventStore()
    invoked = []
    gateway = ToolGovernanceGateway(
        InvalidModifier(), CallableToolExecutor({"echo": lambda args: invoked.append(args)}), store
    )

    result = gateway.execute(call())

    assert result.status == "denied"
    assert result.error_code == "modified_arguments_invalid"
    assert invoked == []
    assert store.list_for_execution("exec-1", "tenant-1")[-1].event_type == "tool_execution_blocked"
