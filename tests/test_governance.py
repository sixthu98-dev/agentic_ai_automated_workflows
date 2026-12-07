from __future__ import annotations

from typing import Any, Mapping

import pytest

from ipl_gateway import (
    Identity,
    IPLDecisionEngine,
    Outcome,
    PolicyConfig,
    RiskLevel,
    ToolGovernanceGateway,
    ToolRequest,
)
from ipl_gateway.gateway import InMemoryAuditSink


def make_request(**overrides: Any) -> ToolRequest:
    values: dict[str, Any] = {
        "request_id": "req-001",
        "identity": Identity(
            subject="agent:test",
            authenticated=True,
            allowed_resources=frozenset({"repo:demo"}),
            permissions=frozenset({"github:create_file"}),
        ),
        "tool_name": "github",
        "resource": "repo:demo",
        "action": "create_file",
        "payload": {"path": "audit/example.txt", "content": "safe"},
        "risk": RiskLevel.LOW,
        "reversible": True,
        "approval_granted": False,
    }
    values.update(overrides)
    return ToolRequest(**values)


def make_gateway(
    executor: Any,
    *,
    transform: Any = None,
    response_validator: Any = None,
) -> tuple[ToolGovernanceGateway, InMemoryAuditSink]:
    engine = IPLDecisionEngine(
        PolicyConfig(
            allowed_tools=frozenset({"github"}),
            input_transform=transform,
        )
    )
    audit = InMemoryAuditSink()
    kwargs = {}
    if response_validator is not None:
        kwargs["response_validator"] = response_validator
    return ToolGovernanceGateway(engine, executor, audit, **kwargs), audit


def test_authorized_request_executes_and_audits() -> None:
    calls: list[tuple[str, Mapping[str, Any]]] = []
    gateway, audit = make_gateway(
        lambda tool, payload: calls.append((tool, payload)) or {"commit": "abc"}
    )

    result = gateway.execute(make_request())

    assert result.status == "SUCCESS"
    assert result.decision.outcome is Outcome.ALLOW
    assert calls == [("github", {"path": "audit/example.txt", "content": "safe"})]
    assert [event.event_type for event in audit.events] == [
        "tool_authorization_decision",
        "tool_response_validated",
    ]


@pytest.mark.parametrize(
    ("request", "reason"),
    [
        (make_request(identity=Identity("agent:test", False)), "identity_not_authenticated"),
        (make_request(resource="repo:other"), "resource_scope_denied"),
        (make_request(action="delete_file"), "capability_not_granted"),
        (make_request(tool_name="shell"), "tool_not_allowlisted"),
    ],
)
def test_unauthorized_requests_fail_closed(request: ToolRequest, reason: str) -> None:
    called = False

    def executor(tool: str, payload: Mapping[str, Any]) -> dict[str, str]:
        nonlocal called
        called = True
        return {"ok": "yes"}

    gateway, _ = make_gateway(executor)
    result = gateway.execute(request)

    assert result.status == "DENY"
    assert result.decision.reason == reason
    assert called is False


def test_high_risk_request_escalates_without_approval() -> None:
    gateway, _ = make_gateway(lambda *_: {"ok": True})
    result = gateway.execute(make_request(risk=RiskLevel.HIGH))

    assert result.status == "ESCALATE"


def test_approved_high_risk_request_can_execute() -> None:
    gateway, _ = make_gateway(lambda *_: {"ok": True})
    result = gateway.execute(
        make_request(risk=RiskLevel.HIGH, approval_granted=True)
    )

    assert result.status == "SUCCESS"


def test_policy_modified_input_is_the_only_input_executed() -> None:
    gateway, _ = make_gateway(
        lambda _tool, payload: dict(payload),
        transform=lambda payload: {**payload, "validated": True},
    )
    result = gateway.execute(make_request())

    assert result.status == "SUCCESS"
    assert result.decision.outcome is Outcome.MODIFY
    assert result.result["validated"] is True


def test_invalid_tool_response_is_rejected_after_execution() -> None:
    gateway, audit = make_gateway(
        lambda *_: {"token": "must-not-be-returned"},
        response_validator=lambda _response: False,
    )
    result = gateway.execute(make_request())

    assert result.status == "REJECTED"
    assert result.result is None
    assert audit.events[-1].event_type == "tool_response_rejected"


def test_non_json_payload_is_denied() -> None:
    gateway, _ = make_gateway(lambda *_: {"ok": True})
    result = gateway.execute(make_request(payload={"not_json": object()}))

    assert result.status == "DENY"
    assert result.decision.reason == "input_payload_not_json_safe"


def test_irreversible_action_requires_approval() -> None:
    gateway, _ = make_gateway(lambda *_: {"ok": True})
    result = gateway.execute(make_request(reversible=False))

    assert result.status == "ESCALATE"
