import pytest

from application.adapters.sqlite_event_store import SQLiteExecutionEventStore
from application.adapters.tool_registry import CallableToolExecutor, StaticAllowlistAuthorizer
from application.ports import ToolCall
from application.runtime import GovernedMessageProcessor
from application.service import GovernedApplicationService
from application.tool_gateway import ToolGovernanceGateway
from quality_assurance.evaluation_slo import BatchSLOPolicy
from quality_assurance.system_evaluation import evaluate_system_execution


pytestmark = pytest.mark.system_wide_evaluation


def test_protocol_to_application_service_to_tool_audit_to_system_evaluation():
    store = SQLiteExecutionEventStore()
    service = GovernedApplicationService(
        ToolGovernanceGateway(
            StaticAllowlistAuthorizer({"multiply"}),
            CallableToolExecutor({"multiply": lambda args: {"product": args["left"] * args["right"]}}),
            store,
        )
    )

    def application_handler(message):
        payload = message["payload"]
        return service.execute_tool(
            ToolCall(
                execution_id=payload["execution_id"],
                tenant_id=payload["tenant_id"],
                trace_id=message["trace_id"],
                tool_name=payload["tool_name"],
                arguments=payload["arguments"],
            )
        )

    processor = GovernedMessageProcessor(
        application_handler,
        clock_ns=iter((1_000_000, 11_000_000)).__next__,
    )
    policy = BatchSLOPolicy(min_success_rate=1.0, max_duration_ms=100)
    report = processor.process_batch(
        [{
            "message_id": "msg-system-1",
            "message_type": "task.execute",
            "source": "system-test",
            "trace_id": "trace-system-1",
            "payload": {
                "execution_id": "exec-system-1",
                "tenant_id": "tenant-system-1",
                "tool_name": "multiply",
                "arguments": {"left": 6, "right": 7},
            },
        }],
        policy,
    )

    evaluation = evaluate_system_execution(report, policy)
    events = store.list_for_execution("exec-system-1", "tenant-system-1")

    assert report.outcomes[0].succeeded is True
    assert report.outcomes[0].result.value == {"product": 42}
    assert evaluation.passed is True
    assert [event.event_type for event in events] == [
        "tool_authorized", "tool_execution_succeeded"
    ]
    assert all(event.trace_id == "trace-system-1" for event in events)
