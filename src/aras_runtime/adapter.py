"""Governed reference adapter implementing the ARAS application boundary."""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator, Mapping, Protocol

from .contracts import (
    GatewayDecision, GatewayOutcome, RunHandle, RunOutcome, RunStatus,
    RuntimeEvent, RuntimeRequest, ToolExecutionResult, ToolIntent,
)
from .control_plane import SQLiteControlPlaneStore, canonical_json, digest
from .errors import (
    ApprovalError, GovernanceUnavailable, InvalidGatewayDecision, RunNotFound,
    StateConflict,
)


class ToolGateway(Protocol):
    async def authorize(self, intent: ToolIntent) -> GatewayDecision: ...


class DeterministicGateway:
    """Local test Gateway. Missing policies and injected failures deny by default."""

    def __init__(self, decisions: Mapping[str, list[GatewayDecision] | GatewayDecision] | None = None) -> None:
        self._decisions = {k: list(v) if isinstance(v, list) else [v] for k, v in (decisions or {}).items()}
        self.calls: list[ToolIntent] = []
        self.available = True

    async def authorize(self, intent: ToolIntent) -> GatewayDecision:
        self.calls.append(intent)
        if not self.available:
            raise GovernanceUnavailable("Gateway unavailable")
        configured = self._decisions.get(intent.tool_name)
        if not configured:
            return GatewayDecision(GatewayOutcome.DENY, "missing-policy", "decision:default-deny", reason_code="POLICY_NOT_FOUND")
        decision = configured.pop(0) if len(configured) > 1 else configured[0]
        # Return malformed fixtures unchanged so the caller can exercise its
        # response-validation boundary (rather than treating bad data as outage).
        return decision


class GovernedRuntimeAdapter:
    """Provider-neutral control-plane adapter; framework execution is injected separately.

    This is a reference implementation for contract and fault-injection tests. It
    does not claim to invoke LangGraph, OpenAI Agents SDK, or Google ADK internally.
    A production FrameworkDriver binds the native framework to this contract.
    """

    def __init__(self, *, runtime_name: str, runtime_version: str,
                 store: SQLiteControlPlaneStore, gateway: ToolGateway) -> None:
        if not runtime_name or not runtime_version:
            raise ValueError("runtime name and version are required")
        self.runtime_name = runtime_name
        self.runtime_version = runtime_version
        self.store = store
        self.gateway = gateway

    async def submit(self, request: RuntimeRequest) -> RunHandle:
        if request.runtime_profile != self.runtime_name:
            raise ValueError("request runtime_profile does not match selected adapter")
        row, duplicate = self.store.create_run(request, self.runtime_name, self.runtime_version)
        if not duplicate:
            self._emit(request, "run.started", int(row["state_version"]), {"status": row["status"]})
        return RunHandle(request.tenant_id, row["run_id"], RunStatus(row["status"]),
                         int(row["state_version"]), row["checkpoint_ref"], duplicate)

    async def stream(self, tenant_id: str, run_id: str, cursor: int | None = None) -> AsyncIterator[RuntimeEvent]:
        self.store.get_run(tenant_id, run_id)
        for event in self.store.list_events(tenant_id, run_id, cursor or 0):
            yield event

    async def get_status(self, tenant_id: str, run_id: str) -> RunOutcome:
        row = self.store.get_run(tenant_id, run_id)
        return RunOutcome(tenant_id, run_id, RunStatus(row["status"]), int(row["state_version"]))

    async def get_checkpoint_ref(self, tenant_id: str, run_id: str) -> str | None:
        return self.store.get_run(tenant_id, run_id)["checkpoint_ref"]

    async def checkpoint(self, tenant_id: str, run_id: str, state: Mapping[str, Any]) -> str:
        row = self.store.get_run(tenant_id, run_id)
        ref = self.store.save_checkpoint(tenant_id, run_id, row["workflow_version"], state)
        self._emit_from_row(row, "checkpoint.saved", int(row["state_version"]), {"checkpoint_ref": ref})
        return ref

    async def resume(self, tenant_id: str, run_id: str, resume_token: str,
                     resolution: Mapping[str, Any]) -> RunHandle:
        row = self.store.get_run(tenant_id, run_id)
        token_hash = hashlib.sha256(resume_token.encode()).hexdigest()
        approval = self.store.get_approval(token_hash)
        if approval is not None:
            if approval["tenant_id"] != tenant_id or approval["run_id"] != run_id:
                raise ApprovalError("approval token scope mismatch")
            if approval["status"] != "PENDING":
                raise ApprovalError("approval token already resolved")
            expires = datetime.fromisoformat(approval["expires_at"])
            if datetime.now(timezone.utc) >= expires:
                self.store.resolve_approval(token_hash, "EXPIRED")
                raise ApprovalError("approval expired")
            choice = resolution.get("decision")
            if choice not in {"APPROVE", "REJECT"}:
                raise ApprovalError("resolution must be APPROVE or REJECT")
            if "arguments" in resolution and digest(dict(resolution["arguments"])) != approval["arguments_sha256"]:
                raise ApprovalError("approval cannot be reused after tool arguments change")
            if "resource_id" in resolution and resolution["resource_id"] != json.loads(approval["resource_scope_json"]).get("resource_id"):
                raise ApprovalError("approval cannot be reused for a different resource")
            if choice == "REJECT":
                self.store.resolve_approval(token_hash, "REJECTED")
                latest = self.store.get_run(tenant_id, run_id)
                updated = self.store.transition(tenant_id, run_id, int(latest["state_version"]), RunStatus.CANCELLED)
                self._emit_from_row(updated, "run.cancelled", int(updated["state_version"]), {"reason": "approval_rejected"})
                return self._handle(updated)
            args = json.loads(approval["arguments_json"])
            intent = ToolIntent(
                tenant_id=tenant_id, run_id=run_id, principal_id=row["principal_id"],
                tool_name=approval["tool_name"], resource_scope=json.loads(approval["resource_scope_json"]),
                arguments=args, arguments_sha256=approval["arguments_sha256"],
                effect_key=approval["effect_key"], policy_context_ref=approval["policy_context_ref"],
                correlation_id=row["correlation_id"], traceparent=json.loads(row["request_json"]).get("traceparent"), approval_ref=f"approval:{token_hash}",
            )
            decision = await self._authorize_fail_closed(intent)
            if decision.outcome != GatewayOutcome.ALLOW:
                raise ApprovalError("Gateway did not authorize the approved action")
            result, duplicate = self.store.execute_effect(
                tenant_id, intent.tool_name, intent.effect_key, intent.arguments_sha256,
                {"resource_id": intent.resource_scope.get("resource_id"), "updated": True},
            )
            self.store.resolve_approval(token_hash, "APPROVED")
            latest = self.store.get_run(tenant_id, run_id)
            updated = self.store.transition(tenant_id, run_id, int(latest["state_version"]), RunStatus.RUNNING)
            self._emit_from_row(updated, "tool.completed", int(updated["state_version"]),
                                {"tool_name": intent.tool_name, "receipt_ref": result["receipt_ref"], "duplicate": duplicate})
            self._emit_from_row(updated, "run.resumed", int(updated["state_version"]), {"reason": "approval_granted"})
            return self._handle(updated)

        # Non-approval resume tokens are checkpoint references. Check tenant, run,
        # immutable workflow version and content digest before accepting recovery.
        state = self.store.load_checkpoint(tenant_id, run_id, resume_token, row["workflow_version"])
        latest = self.store.get_run(tenant_id, run_id)
        updated = self.store.transition(tenant_id, run_id, int(latest["state_version"]), RunStatus.RUNNING)
        self._emit_from_row(updated, "run.resumed", int(updated["state_version"]),
                            {"checkpoint_ref": resume_token, "restored_state_digest": digest(state)})
        return self._handle(updated)

    async def cancel(self, tenant_id: str, run_id: str, reason: str) -> RunOutcome:
        row = self.store.get_run(tenant_id, run_id)
        updated = self.store.transition(tenant_id, run_id, int(row["state_version"]), RunStatus.CANCELLED)
        self._emit_from_row(updated, "run.cancelled", int(updated["state_version"]), {"reason": reason[:128]})
        return RunOutcome(tenant_id, run_id, RunStatus.CANCELLED, int(updated["state_version"]))

    async def invoke_tool(self, *, tenant_id: str, run_id: str, tool_name: str,
                          resource_id: str, arguments: Mapping[str, Any], effect_key: str) -> ToolExecutionResult:
        row = self.store.get_run(tenant_id, run_id)
        args = dict(arguments)
        args_hash = digest(args)
        intent = ToolIntent(
            tenant_id=tenant_id, run_id=run_id, principal_id=row["principal_id"],
            tool_name=tool_name, resource_scope={"resource_id": resource_id},
            arguments=args, arguments_sha256=args_hash, effect_key=effect_key,
            policy_context_ref=row["policy_context_ref"], correlation_id=row["correlation_id"],
            traceparent=json.loads(row["request_json"]).get("traceparent"),
        )
        self._emit_from_row(row, "tool.proposed", int(row["state_version"]),
                            {"tool_name": tool_name, "resource_id": resource_id, "arguments_sha256": args_hash})
        decision = await self._authorize_fail_closed(intent)
        if decision.outcome == GatewayOutcome.DENY:
            self._emit_from_row(row, "tool.denied", int(row["state_version"]),
                                {"tool_name": tool_name, "decision_ref": decision.decision_ref,
                                 "policy_version": decision.policy_version, "arguments_sha256": args_hash})
            return ToolExecutionResult(GatewayOutcome.DENY, False)
        if decision.outcome == GatewayOutcome.ESCALATE:
            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(token.encode()).hexdigest()
            expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
            self.store.save_approval(token_hash, {
                "tenant_id": tenant_id, "run_id": run_id, "tool_name": tool_name,
                "resource_scope": {"resource_id": resource_id}, "arguments": args,
                "arguments_sha256": args_hash, "effect_key": effect_key,
                "policy_context_ref": row["policy_context_ref"],
            }, expires_at)
            latest = self.store.get_run(tenant_id, run_id)
            updated = self.store.transition(tenant_id, run_id, int(latest["state_version"]), RunStatus.WAITING_FOR_APPROVAL)
            self._emit_from_row(updated, "approval.requested", int(updated["state_version"]),
                                {"tool_name": tool_name, "resource_id": resource_id,
                                 "arguments_sha256": args_hash, "decision_ref": decision.decision_ref,
                                 "policy_version": decision.policy_version, "expires_at": expires_at})
            return ToolExecutionResult(GatewayOutcome.ESCALATE, False, resume_token=token)
        if decision.outcome == GatewayOutcome.MODIFY:
            if decision.modified_arguments is None:
                raise InvalidGatewayDecision("MODIFY decision omitted modified arguments")
            args = dict(decision.modified_arguments)
            args_hash = digest(args)
        # The reference effect service is an atomic test double. Production dispatch
        # must use an outbox/inbox and reconcile uncertain external side effects.
        result, duplicate = self.store.execute_effect(
            tenant_id, tool_name, effect_key, args_hash,
            {"resource_id": resource_id, "updated": True, "argument_digest": args_hash},
        )
        self._emit_from_row(row, "tool.started", int(row["state_version"]),
                            {"tool_name": tool_name, "arguments_sha256": args_hash,
                             "decision_ref": decision.decision_ref, "policy_version": decision.policy_version})
        self._emit_from_row(row, "tool.completed", int(row["state_version"]),
                            {"tool_name": tool_name, "receipt_ref": result["receipt_ref"], "duplicate": duplicate})
        return ToolExecutionResult(GatewayOutcome.ALLOW if decision.outcome == GatewayOutcome.ALLOW else GatewayOutcome.MODIFY,
                                   True, result["receipt_ref"], result["result"], duplicate=duplicate)

    async def _authorize_fail_closed(self, intent: ToolIntent) -> GatewayDecision:
        try:
            decision = await self.gateway.authorize(intent)
        except Exception as exc:
            # Deliberately do not propagate an error into a tool execution path.
            raise GovernanceUnavailable("Tool Governance Gateway unavailable; denied by default") from exc
        if not isinstance(decision, GatewayDecision) or not isinstance(decision.outcome, GatewayOutcome):
            raise InvalidGatewayDecision("unknown or malformed Gateway decision")
        if not decision.policy_version or not decision.decision_ref:
            raise InvalidGatewayDecision("Gateway decision lacks evidence references")
        return decision

    def _emit(self, request: RuntimeRequest, event_type: str, state_version: int, payload: Mapping[str, Any]) -> None:
        existing = self.store.list_events(request.tenant_id, request.run_id)
        event = RuntimeEvent.create(event_type=event_type, request=request, runtime=self.runtime_name,
                                    runtime_version=self.runtime_version, sequence_no=len(existing) + 1,
                                    state_version=state_version, payload=payload)
        self.store.append_event(event)

    def _emit_from_row(self, row: Mapping[str, Any], event_type: str, state_version: int, payload: Mapping[str, Any]) -> None:
        data = json.loads(row["request_json"])
        request = RuntimeRequest(
            tenant_id=data["tenant_id"], principal_id=data["principal_id"], run_id=data["run_id"],
            workflow_id=data["workflow_id"], workflow_version=data["workflow_version"],
            idempotency_key=data["idempotency_key"], correlation_id=data["correlation_id"],
            goal=data["goal"], input=data["input"], policy_context_ref=data["policy_context_ref"],
            runtime_profile=data["runtime_profile"], traceparent=data.get("traceparent"),
            context_refs=tuple(data.get("context_refs", ())), evidence_refs=tuple(data.get("evidence_refs", ())),
            metadata=data.get("metadata", {}),
        )
        self._emit(request, event_type, state_version, payload)

    @staticmethod
    def _handle(row: Mapping[str, Any]) -> RunHandle:
        return RunHandle(row["tenant_id"], row["run_id"], RunStatus(row["status"]),
                         int(row["state_version"]), row["checkpoint_ref"], False)
