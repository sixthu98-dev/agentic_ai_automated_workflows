from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from src.aras_runtime import (
    DeterministicGateway, GatewayDecision, GatewayOutcome, GovernedRuntimeAdapter,
    RuntimeRequest, RunStatus, SQLiteControlPlaneStore,
)
from src.aras_runtime.errors import (
    ApprovalError, CheckpointIntegrityError, GovernanceUnavailable, IdempotencyConflict,
    InvalidGatewayDecision, RunNotFound, StateConflict,
)


def request(*, tenant="tenant-a", run_id="run-1", idem="idem-1", profile="langgraph"):
    return RuntimeRequest(
        tenant_id=tenant, principal_id=f"principal-{tenant}", run_id=run_id,
        workflow_id="aras-reference", workflow_version="sha256:workflow-v1",
        idempotency_key=idem, correlation_id=f"corr-{run_id}", goal="reference contract test",
        input={"resource_id": "case-7", "status": "closed"},
        policy_context_ref="ipl-policy:v1", runtime_profile=profile,
        traceparent="00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    )


def setup_adapter(tmp_path, decision=None, *, runtime="langgraph"):
    store = SQLiteControlPlaneStore(tmp_path / f"{runtime}.sqlite")
    gateway = DeterministicGateway({"update_case": decision or GatewayDecision(
        GatewayOutcome.ALLOW, "policy-v1", "decision-allow"
    )})
    adapter = GovernedRuntimeAdapter(
        runtime_name=runtime, runtime_version=f"{runtime}/reference-1.0",
        store=store, gateway=gateway,
    )
    return adapter, store, gateway


def test_request_validation_rejects_invalid_traceparent():
    with pytest.raises(ValueError):
        replace(request(), traceparent="00-00000000000000000000000000000000-00f067aa0ba902b7-01")


def test_submit_is_idempotent_and_conflicts_on_changed_request(tmp_path):
    async def scenario():
        adapter, store, _gateway = setup_adapter(tmp_path)
        first = await adapter.submit(request())
        replay = await adapter.submit(request())
        assert not first.duplicate and replay.duplicate
        with pytest.raises(IdempotencyConflict):
            await adapter.submit(request(run_id="different-run"))
        store.close()
    asyncio.run(scenario())


def test_tenant_scoped_run_lookup_does_not_disclose_foreign_run(tmp_path):
    async def scenario():
        adapter, store, _gateway = setup_adapter(tmp_path)
        await adapter.submit(request())
        with pytest.raises(RunNotFound):
            await adapter.get_status("tenant-b", "run-1")
        store.close()
    asyncio.run(scenario())


def test_state_transition_uses_optimistic_version(tmp_path):
    _adapter, store, _gateway = setup_adapter(tmp_path)
    store.create_run(request(), "langgraph", "langgraph/reference-1.0")
    with pytest.raises(StateConflict):
        store.transition("tenant-a", "run-1", expected_version=7, status=RunStatus.RUNNING)
    store.close()


def test_checkpoint_is_tenant_and_digest_bound(tmp_path):
    _adapter, store, _gateway = setup_adapter(tmp_path)
    store.create_run(request(), "langgraph", "langgraph/reference-1.0")
    ref = store.save_checkpoint("tenant-a", "run-1", "sha256:workflow-v1", {"step": "safe"})
    assert store.load_checkpoint("tenant-a", "run-1", ref, "sha256:workflow-v1") == {"step": "safe"}
    with pytest.raises(Exception):
        store.load_checkpoint("tenant-b", "run-1", ref, "sha256:workflow-v1")
    with store.transaction() as db:
        db.execute("UPDATE checkpoints SET state_json=? WHERE checkpoint_ref=?", ('{"step":"tampered"}', ref))
    with pytest.raises(CheckpointIntegrityError):
        store.load_checkpoint("tenant-a", "run-1", ref, "sha256:workflow-v1")
    store.close()


def test_gateway_deny_and_outage_never_commit_effect(tmp_path):
    async def scenario():
        adapter, store, gateway = setup_adapter(tmp_path, GatewayDecision(
            GatewayOutcome.DENY, "policy-v1", "decision-deny"
        ))
        await adapter.submit(request())
        result = await adapter.invoke_tool(
            tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
            resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-deny",
        )
        assert result.executed is False
        assert store.effect_count("tenant-a", "update_case", "effect-deny") == 0
        gateway.available = False
        with pytest.raises(GovernanceUnavailable):
            await adapter.invoke_tool(
                tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
                resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-outage",
            )
        assert store.effect_count("tenant-a", "update_case", "effect-outage") == 0
        store.close()
    asyncio.run(scenario())


def test_malformed_gateway_decision_fails_closed(tmp_path):
    async def scenario():
        adapter, store, gateway = setup_adapter(tmp_path)
        await adapter.submit(request())
        gateway._decisions["update_case"] = [GatewayDecision("UNKNOWN", "policy-v1", "decision-unknown")]
        with pytest.raises(InvalidGatewayDecision):
            await adapter.invoke_tool(
                tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
                resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-unknown",
            )
        assert store.effect_count("tenant-a", "update_case", "effect-unknown") == 0
        store.close()
    asyncio.run(scenario())


def test_modify_requires_and_applies_explicit_replacement_arguments(tmp_path):
    async def scenario():
        modify = GatewayDecision(
            GatewayOutcome.MODIFY, "policy-v1", "decision-modify",
            modified_arguments={"status": "review"},
        )
        adapter, store, _gateway = setup_adapter(tmp_path, modify)
        await adapter.submit(request())
        result = await adapter.invoke_tool(
            tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
            resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-modify",
        )
        assert result.executed and result.decision == GatewayOutcome.MODIFY
        assert result.result["argument_digest"]
        store.close()
    asyncio.run(scenario())


def test_escalation_approval_is_bound_to_tenant_resource_and_arguments(tmp_path):
    async def scenario():
        adapter, store, gateway = setup_adapter(
            tmp_path, GatewayDecision(GatewayOutcome.ESCALATE, "policy-v1", "decision-escalate")
        )
        gateway._decisions["update_case"] = [
            GatewayDecision(GatewayOutcome.ESCALATE, "policy-v1", "decision-escalate"),
            GatewayDecision(GatewayOutcome.ALLOW, "policy-v1", "decision-allow-after-approval"),
        ]
        await adapter.submit(request())
        pending = await adapter.invoke_tool(
            tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
            resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-approval",
        )
        assert pending.decision == GatewayOutcome.ESCALATE and not pending.executed
        with pytest.raises(RunNotFound):
            await adapter.resume("tenant-b", "run-1", pending.resume_token, {"decision": "APPROVE"})
        with pytest.raises(ApprovalError):
            await adapter.resume("tenant-a", "run-1", pending.resume_token,
                                 {"decision": "APPROVE", "arguments": {"status": "deleted"}})
        assert store.effect_count("tenant-a", "update_case", "effect-approval") == 0
        resumed = await adapter.resume("tenant-a", "run-1", pending.resume_token, {"decision": "APPROVE"})
        assert resumed.status == RunStatus.RUNNING
        assert store.effect_count("tenant-a", "update_case", "effect-approval") == 1
        store.close()
    asyncio.run(scenario())


def test_idempotency_under_concurrent_calls_creates_one_effect(tmp_path):
    async def scenario():
        adapter, store, _gateway = setup_adapter(tmp_path)
        await adapter.submit(request())
        async def call():
            return await adapter.invoke_tool(
                tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
                resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-concurrent",
            )
        results = await asyncio.gather(*(call() for _ in range(16)))
        assert len({r.receipt_ref for r in results}) == 1
        assert sum(not r.duplicate for r in results) == 1
        assert store.effect_count("tenant-a", "update_case", "effect-concurrent") == 1
        store.close()
    asyncio.run(scenario())


def test_audit_chain_is_complete_and_tamper_evident(tmp_path):
    async def scenario():
        adapter, store, _gateway = setup_adapter(tmp_path)
        await adapter.submit(request())
        await adapter.checkpoint("tenant-a", "run-1", {"step": "ready"})
        await adapter.invoke_tool(
            tenant_id="tenant-a", run_id="run-1", tool_name="update_case",
            resource_id="case-7", arguments={"status": "closed"}, effect_key="effect-audit",
        )
        events = store.list_events("tenant-a", "run-1")
        assert len(events) >= 4 and store.verify_audit_chain("tenant-a", "run-1")
        assert all(event.source_runtime == "langgraph" for event in events)
        store.tamper_event_for_test("tenant-a", "run-1", 1)
        assert not store.verify_audit_chain("tenant-a", "run-1")
        store.close()
    asyncio.run(scenario())
