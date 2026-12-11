"""Integration tests for the real IPL -> Gateway -> adapter execution path.

All adapters are deterministic in-memory fakes. No network calls or real
credential material are used.
"""
from __future__ import annotations

import pytest

from ipl.github_operation_policy import GitHubOperationPolicy
from orchestration.github_operation_orchestrator import GitHubOperationOrchestrator
from integrations.github.runtime_gateway import (
    GitHubOperationRequest,
    GitHubResourceEvidence,
    GitHubToolGateway,
    OperationApprovalEvidence,
    StrictGitHubResponseValidator,
    VerifiedWorkloadIdentity,
    canonical_request_digest,
)


OWNER = "sixthu98-dev"
REPO = "agentic_ai_automated_workflows"
FULL_NAME = f"{OWNER}/{REPO}"
REPOSITORY_ID = 1472236129


class FakeIdentity:
    def __init__(self, *, valid=True, issuer="https://issuer.example.test",
                 audience="github-governance-gateway", organization_id=10001,
                 expires_at=1_900_000_000):
        self.valid = valid
        self.issuer = issuer
        self.audience = audience
        self.organization_id = organization_id
        self.expires_at = expires_at
        self.calls = 0

    def verify(self, request):
        self.calls += 1
        return VerifiedWorkloadIdentity(
            principal=request.actor_identity_ref if self.valid else "different-principal",
            issuer=self.issuer,
            subject="system:ci:runtime-test",
            audience=self.audience,
            expires_at_epoch=self.expires_at,
            organization_id=self.organization_id,
            verified=self.valid,
        )

class FakeResource:
    def __init__(self, *, valid=True, repository_id=REPOSITORY_ID, permissions=None):
        self.valid = valid
        self.repository_id = repository_id
        self.permissions = frozenset({"contents:read"}) if permissions is None else permissions
        self.calls = 0

    def verify(self, request, identity):
        self.calls += 1
        return GitHubResourceEvidence(
            owner=request.owner,
            repository=f"{request.owner}/{request.repository}",
            repository_id=self.repository_id,
            permissions=self.permissions,
            verified=self.valid,
            source="synthetic-test-fixture",
            observed_at_epoch=1_796_900_000,
        )


class FakeApproval:
    def __init__(self, status="NOT_REQUIRED", *, digest=None, authorized=False):
        self.status = status
        self.digest = digest
        self.authorized = authorized

    def verify(self, request):
        return OperationApprovalEvidence(
            status=self.status,
            request_digest=self.digest,
            approver="test-approver" if self.authorized else None,
            approver_authorized=self.authorized,
            expires_at_epoch=1_900_000_000 if self.authorized else None,
            approval_id="approval-test-001" if self.authorized else None,
        )


class RecordingCredentials:
    def __init__(self):
        self.calls = 0

    def resolve(self, *, request, identity, resource):
        self.calls += 1
        return object()  # opaque handle; no secret bytes


class RecordingExecutor:
    def __init__(self, response=None):
        self.calls = 0
        self.response = response or {
            "status_code": 200,
            "repository_id": REPOSITORY_ID,
            "full_name": FULL_NAME,
            "head_sha": None,
        }

    def execute(self, *, request, credential):
        self.calls += 1
        return self.response


class RecordingAudit:
    def __init__(self, *, fail_on=None):
        self.events = []
        self.fail_on = fail_on

    def append(self, event):
        if self.fail_on == event.get("phase"):
            raise OSError("synthetic audit persistence failure")
        self.events.append(dict(event))


class RecordingState:
    def __init__(self):
        self.calls = []

    def advance(self, *, request_id, expected_version, result):
        self.calls.append((request_id, expected_version, result))


def make_request(**changes):
    values = dict(
        request_id="req-runtime-001",
        actor_identity_ref="workload:github-ci",
        owner=OWNER,
        repository=REPO,
        repository_id=REPOSITORY_ID,
        operation_id="repo.contents.read",
        method="GET",
        path=f"/repos/{FULL_NAME}/contents/README.md",
        branch="feature/runtime-gateway-test",
        expected_sha=None,
        payload={},
        trace_id="trace-runtime-001",
    )
    values.update(changes)
    return GitHubOperationRequest(**values)


def make_gateway(*, identity=None, resource=None, approval=None, response=None, audit=None):
    identity = identity or FakeIdentity()
    resource = resource or FakeResource()
    approval = approval or FakeApproval()
    credentials = RecordingCredentials()
    executor = RecordingExecutor(response=response)
    audit = audit or RecordingAudit()
    state = RecordingState()
    policy = GitHubOperationPolicy(
        required_permissions={"repo.contents.read": frozenset({"contents:read"})}
    )
    gateway_impl = GitHubToolGateway(
        identity_verifier=identity,
        resource_verifier=resource,
        approval_verifier=approval,
        policy=policy,
        credential_resolver=credentials,
        executor=executor,
        response_validator=StrictGitHubResponseValidator(),
        audit_sink=audit,
        state_repository=state,
        expected_issuer="https://issuer.example.test",
        expected_audience="github-governance-gateway",
        expected_organization_id=10001,
        clock=lambda: 1_796_947_200,
    )
    return GitHubOperationOrchestrator(gateway=gateway_impl), identity, resource, credentials, executor, audit, state


def test_allow_runs_preflight_then_credentials_executor_validation_and_state():
    gateway, identity, resource, credentials, executor, audit, state = make_gateway()
    result = gateway.execute(make_request(), expected_state_version=7)

    assert result.outcome == "ALLOW"
    assert result.state_advanced is True
    assert identity.calls == resource.calls == 1
    assert credentials.calls == executor.calls == 1
    assert len(state.calls) == 1
    assert state.calls[0][1] == 7
    assert [event["phase"] for event in audit.events] == [
        "authorized", "completed"
    ]


@pytest.mark.parametrize(
    "identity,resource,request_override,approval,expected_reason",
    [
        (FakeIdentity(valid=False), FakeResource(), None, FakeApproval(),
         "G1_IDENTITY_EVIDENCE_UNVERIFIED"),
        (FakeIdentity(), FakeResource(valid=False), None, FakeApproval(),
         "G1_RESOURCE_EVIDENCE_UNVERIFIED"),
        (FakeIdentity(), FakeResource(repository_id=999), None, FakeApproval(),
         "G1_RESOURCE_SCOPE_MISMATCH"),
        (FakeIdentity(), FakeResource(permissions=frozenset()), None, FakeApproval(),
         "G1_PERMISSION_INSUFFICIENT"),
        (FakeIdentity(), FakeResource(), None, FakeApproval("PENDING"),
         "G1_IPL_APPROVAL_REQUIRED"),
        (FakeIdentity(), FakeResource(), None, FakeApproval("REJECTED"),
         "G1_IPL_APPROVAL_INVALID"),
    ],
)
def test_preflight_deny_or_escalate_never_resolves_credentials_or_executes(
    identity, resource, request_override, approval, expected_reason
):
    gateway, _, _, credentials, executor, _, state = make_gateway(
        identity=identity, resource=resource, approval=approval
    )
    result = gateway.execute(request_override or make_request())

    assert result.outcome in {"DENY", "ESCALATE"}
    assert result.reason_code == expected_reason
    assert credentials.calls == 0
    assert executor.calls == 0
    assert state.calls == []


@pytest.mark.parametrize("identity", [
    FakeIdentity(issuer="https://untrusted.example.test"),
    FakeIdentity(audience="wrong-audience"),
    FakeIdentity(organization_id=999),
    FakeIdentity(expires_at=1_796_947_200),
])
def test_wrong_issuer_audience_org_or_expired_identity_is_denied(identity):
    gateway, _, _, credentials, executor, _, state = make_gateway(identity=identity)
    result = gateway.execute(make_request())
    assert result.outcome == "DENY"
    assert result.reason_code == "G1_IDENTITY_EVIDENCE_UNVERIFIED"
    assert credentials.calls == executor.calls == 0
    assert state.calls == []


def test_main_branch_write_is_denied_before_credential_resolution():
    gateway, _, _, credentials, executor, _, state = make_gateway()
    request = make_request(method="POST", branch="main", operation_id="repo.contents.read")
    result = gateway.execute(request)

    assert result.outcome == "DENY"
    assert result.reason_code == "G1_PROTECTED_BRANCH_WRITE_DENIED"
    assert credentials.calls == executor.calls == 0
    assert state.calls == []


def test_unknown_operation_is_denied_before_credential_resolution():
    gateway, _, _, credentials, executor, _, _ = make_gateway()
    result = gateway.execute(make_request(operation_id="unknown.operation"))
    assert result.outcome == "DENY"
    assert result.reason_code == "G1_OPERATION_NOT_REGISTERED"
    assert credentials.calls == executor.calls == 0


def test_approval_must_be_bound_to_canonical_request_digest():
    request = make_request()
    approval = FakeApproval(
        "APPROVED", digest="0" * 64, authorized=True
    )
    gateway, _, _, credentials, executor, _, _ = make_gateway(approval=approval)
    result = gateway.execute(request)

    assert result.outcome == "DENY"
    assert result.reason_code == "G1_IPL_APPROVAL_BINDING_MISMATCH"
    assert credentials.calls == executor.calls == 0
    assert canonical_request_digest(request) != "0" * 64


def test_approved_request_digest_and_authority_are_required():
    request = make_request()
    approval = FakeApproval(
        "APPROVED", digest=canonical_request_digest(request), authorized=True
    )
    gateway, _, _, credentials, executor, _, state = make_gateway(approval=approval)
    result = gateway.execute(request)

    assert result.outcome == "ALLOW"
    assert credentials.calls == executor.calls == 1
    assert result.state_advanced is True
    assert len(state.calls) == 1


def test_wrong_response_repository_never_advances_state():
    gateway, _, _, credentials, executor, _, state = make_gateway(
        response={
            "status_code": 200,
            "repository_id": 999,
            "full_name": FULL_NAME,
            "head_sha": None,
        }
    )
    result = gateway.execute(make_request())

    assert result.outcome == "DENY"
    assert result.reason_code == "G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH"
    assert credentials.calls == executor.calls == 1
    assert state.calls == []
    assert result.state_advanced is False


def test_wrong_response_sha_never_advances_state():
    gateway, _, _, _, _, _, state = make_gateway(
        response={
            "status_code": 200,
            "repository_id": REPOSITORY_ID,
            "full_name": FULL_NAME,
            "head_sha": "a" * 40,
        }
    )
    result = gateway.execute(make_request(expected_sha="b" * 40))
    assert result.outcome == "DENY"
    assert result.reason_code == "G1_RESPONSE_SHA_MISMATCH"
    assert state.calls == []


def test_audit_failure_before_credential_resolution_fails_closed():
    audit = RecordingAudit(fail_on="authorized")
    gateway, _, _, credentials, executor, _, state = make_gateway(audit=audit)
    result = gateway.execute(make_request())

    assert result.outcome == "DENY"
    assert result.reason_code == "G1_GATEWAY_ADAPTER_FAILURE"
    assert credentials.calls == executor.calls == 0
    assert state.calls == []


def test_state_failure_after_external_execution_is_not_reported_as_success():
    class FailingState:
        def advance(self, **kwargs):
            raise OSError("synthetic persistence failure")

    gateway, _, _, credentials, executor, _, _ = make_gateway()
    gateway._gateway._state = FailingState()
    result = gateway.execute(make_request())

    assert credentials.calls == executor.calls == 1
    assert result.outcome == "DENY"
    assert result.reason_code == "G1_GATEWAY_ADAPTER_FAILURE"
    assert result.state_advanced is False
