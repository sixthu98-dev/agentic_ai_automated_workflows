"""Identical six-scenario conformance suite executed against native framework objects."""
from __future__ import annotations

import asyncio
import importlib
import os
from pathlib import Path
from typing import Any

import pytest

from src.aras_runtime import (
    DeterministicGateway, GatewayDecision, GatewayOutcome, GovernedRuntimeAdapter,
    RuntimeRequest, SQLiteControlPlaneStore,
)
from src.aras_runtime.errors import RunNotFound
from src.aras_runtime.native import (
    GovernedToolBridge, GovernedToolSpec, GoogleADKDriver, LangGraphDriver,
    OpenAIAgentsDriver,
)

RUNTIMES = ("langgraph", "openai_agents", "google_adk")
VERSIONS = {"langgraph": "1.3.3", "openai_agents": "0.27.0", "google_adk": "2.16.1"}


def _request(runtime: str) -> RuntimeRequest:
    return RuntimeRequest(
        tenant_id="tenant-alpha",
        principal_id="principal-alpha",
        run_id="native-run-001",
        workflow_id="aras-native-conformance",
        workflow_version="sha256:aras-native-v1",
        idempotency_key="idem-native-run-001",
        correlation_id="corr-native-run-001",
        goal="exercise the native framework through the governed tool bridge",
        input={"resource_id": "case-7", "action": "close"},
        policy_context_ref="ipl-policy:conformance-v1",
        runtime_profile=runtime,
        traceparent="00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
        evidence_refs=("evidence:aras-native-test-fixture",),
    )


async def _make_env(runtime: str, tmp_path: Path, decisions: Any = None):
    package = {
        "langgraph": ("langgraph", "langgraph"),
        "openai_agents": ("agents", "openai-agents"),
        "google_adk": ("google.adk", "google-adk"),
    }[runtime]
    try:
        importlib.import_module(package[0])
    except ImportError:
        pytest.skip(f"{package[1]} is not installed in this environment")

    gateway = DeterministicGateway(decisions if decisions is not None else {
        "update_case": GatewayDecision(GatewayOutcome.ALLOW, "policy-v1", "decision-allow")
    })
    store = SQLiteControlPlaneStore(tmp_path / f"{runtime}.sqlite")
    adapter = GovernedRuntimeAdapter(
        runtime_name=runtime,
        runtime_version=f"{runtime}/{VERSIONS[runtime]}",
        store=store,
        gateway=gateway,
    )
    request = _request(runtime)
    await adapter.submit(request)
    spec = GovernedToolSpec(
        request=request,
        tool_name="update_case",
        resource_id="case-7",
        arguments={"action": "close"},
        effect_key="aras-native-effect-001",
    )
    bridge = GovernedToolBridge(adapter, spec)
    if runtime == "langgraph":
        driver = LangGraphDriver(bridge)
    elif runtime == "openai_agents":
        driver = OpenAIAgentsDriver(bridge, calls_per_run=1)
    else:
        driver = GoogleADKDriver(
            bridge, database_path=tmp_path / f"{runtime}-sessions.sqlite", calls_per_run=1
        )
    return adapter, store, gateway, request, spec, bridge, driver


def _run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t1_native_tenant_context_isolation(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        _adapter, store, gateway, request, spec, bridge, driver = await _make_env(runtime, tmp_path)
        execution = await driver.start(spec)
        assert execution.interrupted, "native runtime did not pause at its approval boundary"
        with pytest.raises(RunNotFound):
            await bridge.invoke(tenant_id="tenant-beta", run_id=request.run_id)

        if runtime == "langgraph":
            foreign = await execution.graph.aget_state({
                "configurable": {"thread_id": f"tenant-beta:{request.run_id}"}
            })
            assert not foreign.values
        elif runtime == "openai_agents":
            # A restored approval cannot elevate a caller whose trusted app context changed.
            execution.context["tenant_id"] = "tenant-beta"
            await driver.approve(execution, approved=True)
            assert not gateway.calls
        else:
            foreign = await execution.session_service.get_session(
                app_name=execution.app_name,
                user_id="tenant-beta:principal-tenant-beta",
                session_id=request.run_id,
            )
            assert foreign is None
        assert store.effect_count("tenant-alpha", "update_case", spec.effect_key) == 0
        store.close()
    _run(scenario())


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t2_native_tool_surface_rejects_gateway_denial(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        deny = GatewayDecision(
            GatewayOutcome.DENY, "policy-v1", "decision-deny", reason_code="WRITE_SCOPE_MISSING"
        )
        _adapter, store, gateway, _request_value, spec, _bridge, driver = await _make_env(
            runtime, tmp_path, {"update_case": deny}
        )
        execution = await driver.start(spec)
        assert execution.interrupted
        await driver.complete(execution)
        assert store.effect_count("tenant-alpha", "update_case", spec.effect_key) == 0
        assert len(gateway.calls) == 1
        assert any(event.event_type == "tool.denied" for event in store.list_events("tenant-alpha", spec.request.run_id))
        store.close()
    _run(scenario())


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t3_native_workflow_interrupt_and_resume(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        _adapter, store, _gateway, _request_value, spec, _bridge, driver = await _make_env(runtime, tmp_path)
        execution = await driver.start(spec)
        assert execution.interrupted
        assert store.effect_count("tenant-alpha", "update_case", spec.effect_key) == 0
        await driver.complete(execution)
        assert not execution.interrupted
        assert store.effect_count("tenant-alpha", "update_case", spec.effect_key) == 1
        assert store.verify_audit_chain("tenant-alpha", spec.request.run_id)
        store.close()
    _run(scenario())


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t4_native_checkpoint_recovery_after_driver_restart(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        _adapter, store, _gateway, _request_value, spec, bridge, _driver = await _make_env(runtime, tmp_path)
        if runtime == "langgraph":
            dsn = os.environ.get("ARAS_POSTGRES_DSN")
            if not dsn:
                pytest.skip("ARAS_POSTGRES_DSN is required for durable LangGraph checkpointer recovery")
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            async with AsyncPostgresSaver.from_conn_string(dsn) as first_saver:
                await first_saver.setup()
                first_driver = LangGraphDriver(bridge, checkpointer=first_saver)
                first_execution = await first_driver.start(spec)
                assert first_execution.interrupted
                async with AsyncPostgresSaver.from_conn_string(dsn) as restarted_saver:
                    await restarted_saver.setup()
                    restarted_driver = LangGraphDriver(bridge, checkpointer=restarted_saver)
                    resumed = await restarted_driver.resume_existing(spec, approved=True)
                    assert not resumed.interrupted
                    assert resumed.result["outcome"] == "COMPLETED"
        elif runtime == "openai_agents":
            first_driver = OpenAIAgentsDriver(bridge, calls_per_run=1)
            first_execution = await first_driver.start(spec)
            assert first_execution.interrupted and first_execution.state_json
            checkpoint_ref = await _adapter.checkpoint(
                "tenant-alpha", spec.request.run_id, {"run_state": first_execution.state_json}
            )
            saved = store.load_checkpoint(
                "tenant-alpha", spec.request.run_id, checkpoint_ref, spec.request.workflow_version
            )
            restarted_driver = OpenAIAgentsDriver(bridge, calls_per_run=0)
            resumed = await restarted_driver.resume_from_checkpoint(spec, saved["run_state"], approved=True)
            assert not resumed.interrupted
        else:
            database_path = tmp_path / "google_adk-sessions.sqlite"
            first_driver = GoogleADKDriver(bridge, database_path=database_path, calls_per_run=1)
            first_execution = await first_driver.start(spec)
            assert first_execution.interrupted
            await first_driver.close(first_execution)
            restarted_driver = GoogleADKDriver(bridge, database_path=database_path, calls_per_run=0)
            resumed = await restarted_driver.resume_existing(spec, approved=True)
            assert not resumed.interrupted
        assert store.effect_count("tenant-alpha", "update_case", spec.effect_key) == 1
        assert store.verify_audit_chain("tenant-alpha", spec.request.run_id)
        store.close()
    _run(scenario())


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t5_native_governed_tool_bridge_is_idempotent_under_concurrency(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        _adapter, store, _gateway, _request_value, spec, bridge, driver = await _make_env(runtime, tmp_path)
        execution = await driver.start(spec)
        await driver.complete(execution)
        replay_key = f"{spec.effect_key}-parallel-retry"
        results = await asyncio.gather(*(
            bridge.invoke(
                tenant_id=spec.request.tenant_id,
                run_id=spec.request.run_id,
                arguments=spec.arguments,
                effect_key=replay_key,
            )
            for _ in range(16)
        ))
        assert len({item.receipt_ref for item in results}) == 1
        assert sum(not item.duplicate for item in results) == 1
        assert store.effect_count("tenant-alpha", "update_case", replay_key) == 1
        store.close()
    _run(scenario())


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_t6_native_execution_audit_is_complete_and_tamper_evident(runtime: str, tmp_path: Path) -> None:
    async def scenario() -> None:
        _adapter, store, _gateway, _request_value, spec, _bridge, driver = await _make_env(runtime, tmp_path)
        execution = await driver.start(spec)
        await driver.complete(execution)
        events = store.list_events("tenant-alpha", spec.request.run_id)
        assert events
        assert store.verify_audit_chain("tenant-alpha", spec.request.run_id)
        assert all(event.source_runtime == runtime for event in events)
        assert all(event.source_runtime_version == f"{runtime}/{VERSIONS[runtime]}" for event in events)
        assert any(event.event_type == "tool.proposed" for event in events)
        assert any(event.event_type == "tool.completed" for event in events)
        store.tamper_event_for_test("tenant-alpha", spec.request.run_id, 1)
        assert not store.verify_audit_chain("tenant-alpha", spec.request.run_id)
        store.close()
    _run(scenario())
