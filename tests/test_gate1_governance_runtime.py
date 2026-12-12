"""Deterministic Gate 1 runtime tests; no live Enterprise or credentials."""
from datetime import datetime, timedelta, timezone

import pytest

from integrations.github.gate1 import (
    ApprovalEvidence,
    CredentialEvidence,
    EnterprisePatPolicyEvidence,
    Gate1Evaluator,
    Gate1Policy,
    Gate1Request,
    PrincipalEvidence,
)

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
OWNER = "example-org"
REPO = "service"
REPO_ID = 123456
DIGEST = "a" * 64


def make_request(**changes):
    values = dict(
        request_id="req-001", principal_ref="user:octocat",
        credential_type="fine_grained_pat", owner=OWNER, repository=REPO,
        repository_id=REPO_ID, operation_id="repo.contents.read",
        required_permissions=frozenset({"contents:read"}),
        request_digest=DIGEST, trace_id="trace-001",
    )
    values.update(changes)
    return Gate1Request(**values)


def make_principal(**changes):
    values = dict(
        verified=True, principal_ref="user:octocat", subject="user-123",
        issuer="https://issuer.example", audience="github-governance-gateway",
        expires_at=NOW + timedelta(hours=1), github_login="octocat",
        actor_kind="user", observed_at=NOW - timedelta(minutes=1),
    )
    values.update(changes)
    return PrincipalEvidence(**values)


def make_credential(**changes):
    values = dict(
        verified=True, credential_type="fine_grained_pat",
        principal_ref="user:octocat", owner=OWNER, repository=f"{OWNER}/{REPO}",
        repository_id=REPO_ID, permissions=frozenset({"contents:read"}),
        credential_fingerprint="1" * 32, observed_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        created_at=NOW - timedelta(days=30),
    )
    values.update(changes)
    return CredentialEvidence(**values)


def make_enterprise(**changes):
    values = dict(
        verified=True, fine_grained_access="ALLOW",
        classic_access="ALLOW", organization_access="ALLOW",
        fine_grained_approval="DISABLE_APPROVAL",
        organization_approval="DO_NOT_REQUIRE_APPROVAL",
        observed_at=NOW - timedelta(minutes=1),
    )
    values.update(changes)
    return EnterprisePatPolicyEvidence(**values)


def evaluate(request=None, principal=None, credential=None, enterprise=None,
             approval=None, policy=None):
    evaluator = Gate1Evaluator(
        policy or Gate1Policy(
            version="test-v1", expected_issuer="https://issuer.example",
            approval_gated_operations=frozenset({"repo.contents.write"}),
        ),
        clock=lambda: NOW,
    )
    return evaluator.evaluate(
        request or make_request(), principal=principal or make_principal(),
        credential=credential or make_credential(),
        enterprise_pat_policy=enterprise or make_enterprise(), approval=approval,
    )


def test_fine_grained_pat_passes_all_five_control_boundaries():
    decisions = evaluate()
    assert [d.module_id for d in decisions] == ["G1-M01", "G1-M02", "G1-C01", "G1-M03", "G1-M04"]
    assert all(d.outcome == "ALLOW" for d in decisions)


@pytest.mark.parametrize("principal,reason", [
    (make_principal(verified=False), "G1_IDENTITY_EVIDENCE_UNVERIFIED"),
    (make_principal(issuer="https://attacker.example"), "G1_IDENTITY_EVIDENCE_UNVERIFIED"),
    (make_principal(expires_at=NOW), "G1_IDENTITY_EVIDENCE_UNVERIFIED"),
    (make_principal(principal_ref="user:forged"), "G1_IDENTITY_EVIDENCE_UNVERIFIED"),
])
def test_m01_fails_closed(principal, reason):
    decisions = evaluate(principal=principal)
    assert decisions[-1].module_id == "G1-M01"
    assert decisions[-1].outcome == "DENY"
    assert decisions[-1].reason_code == reason


def test_m02_denies_unknown_enterprise_policy_and_restricted_private_pat():
    unknown = evaluate(enterprise=make_enterprise(fine_grained_access="UNKNOWN"))
    restricted = evaluate(enterprise=make_enterprise(fine_grained_access="RESTRICT"))
    assert unknown[-1].reason_code == "G1_GHE_PAT_POLICY_UNVERIFIED"
    assert restricted[-1].reason_code == "G1_GHE_PAT_ACCESS_RESTRICTED"


def test_m02_public_read_exception_does_not_bypass_other_gates():
    request = make_request(is_public_resource=True)
    enterprise = make_enterprise(fine_grained_access="RESTRICT",
                                  fine_grained_approval="REQUIRE_APPROVAL")
    decisions = evaluate(request=request, enterprise=enterprise)
    assert decisions[-1].outcome == "ALLOW"
    assert decisions[-1].reason_code == "G1_APPROVAL_GOVERNANCE_VALID"


def test_m02_does_not_treat_app_installation_token_as_pat():
    request = make_request(credential_type="github_app_installation")
    principal = make_principal(actor_kind="app", principal_ref=request.principal_ref)
    credential = make_credential(
        credential_type="github_app_installation",
        installation_repositories=frozenset({REPO_ID}),
    )
    decisions = evaluate(request=request, principal=principal, credential=credential)
    assert "G1-M02" not in [d.module_id for d in decisions]
    assert decisions[-1].outcome == "ALLOW"


def test_c01_rejects_repository_id_or_name_mismatch():
    decisions = evaluate(credential=make_credential(repository_id=999))
    assert decisions[-1].module_id == "G1-C01"
    assert decisions[-1].reason_code == "G1_RESOURCE_SCOPE_MISMATCH"


def test_c01_requires_exact_app_installation_repository_selection():
    request = make_request(credential_type="github_app_installation")
    principal = make_principal(actor_kind="app")
    credential = make_credential(
        credential_type="github_app_installation",
        installation_repositories=frozenset({999}),
    )
    decisions = evaluate(request=request, principal=principal, credential=credential)
    assert decisions[-1].reason_code == "G1_RESOURCE_SCOPE_MISMATCH"


def test_m03_rejects_missing_and_expired_pat_expiry():
    missing = evaluate(credential=make_credential(expires_at=None))
    expired = evaluate(credential=make_credential(expires_at=NOW))
    assert missing[-1].reason_code == "G1_PAT_LIFECYCLE_EXPIRY_MISSING"
    assert expired[-1].reason_code == "G1_PAT_LIFECYCLE_EXPIRED"


def test_m03_enforces_fine_grained_pat_lifetime_from_creation_evidence():
    credential = make_credential(
        created_at=NOW - timedelta(days=367),
        expires_at=NOW + timedelta(days=1),
    )
    decisions = evaluate(credential=credential)
    assert decisions[-1].reason_code == "G1_PAT_LIFECYCLE_MAX_AGE_EXCEEDED"


def test_m03_uses_app_token_expires_at_not_pat_expiry_semantics():
    request = make_request(credential_type="github_app_installation")
    principal = make_principal(actor_kind="app")
    credential = make_credential(
        credential_type="github_app_installation",
        installation_repositories=frozenset({REPO_ID}),
        expires_at=NOW + timedelta(hours=1),
    )
    decisions = evaluate(request=request, principal=principal, credential=credential)
    assert decisions[-2].reason_code == "G1_APP_TOKEN_LIFECYCLE_VALID"


def test_m04_escalates_when_ipl_approval_is_pending():
    request = make_request(operation_id="repo.contents.write")
    approval = ApprovalEvidence(
        github_pat_status="NOT_REQUIRED", ipl_status="PENDING"
    )
    decisions = evaluate(request=request, approval=approval)
    assert decisions[-1].outcome == "ESCALATE"
    assert decisions[-1].reason_code == "G1_IPL_APPROVAL_REQUIRED"


def test_m04_rejects_wrong_digest_and_replayed_approval():
    request = make_request(operation_id="repo.contents.write")
    wrong_digest = ApprovalEvidence(
        github_pat_status="NOT_REQUIRED", ipl_status="APPROVED",
        request_digest="b" * 64, approver_ref="user:admin",
        approver_authorized=True, approval_id="approval-1",
        expires_at=NOW + timedelta(minutes=5),
    )
    replayed = ApprovalEvidence(
        github_pat_status="NOT_REQUIRED", ipl_status="APPROVED",
        request_digest=DIGEST, approver_ref="user:admin",
        approver_authorized=True, approval_id="approval-2",
        expires_at=NOW + timedelta(minutes=5), replayed=True,
    )
    assert evaluate(request=request, approval=wrong_digest)[-1].reason_code == "G1_IPL_APPROVAL_INVALID"
    assert evaluate(request=request, approval=replayed)[-1].reason_code == "G1_IPL_APPROVAL_INVALID"


def test_m04_requires_github_pat_approval_when_enterprise_requires_it():
    enterprise = make_enterprise(fine_grained_approval="REQUIRE_APPROVAL")
    decisions = evaluate(enterprise=enterprise)
    assert decisions[-1].reason_code == "G1_GHE_APPROVAL_UNVERIFIED"


def test_classic_pat_approval_is_not_applicable_but_access_policy_remains():
    request = make_request(credential_type="classic_pat")
    credential = make_credential(credential_type="classic_pat")
    enterprise = make_enterprise(fine_grained_approval="UNKNOWN")
    classic_policy = Gate1Policy(
        version="test-v1", expected_issuer="https://issuer.example",
        allowed_pat_types=frozenset({"fine_grained_pat", "classic_pat"}),
    )
    decisions = evaluate(
        request=request, credential=credential, enterprise=enterprise,
        policy=classic_policy,
    )
    assert decisions[-1].outcome == "ALLOW"
    assert decisions[-1].reason_code == "G1_APPROVAL_GOVERNANCE_VALID"


def test_public_exception_does_not_bypass_ipl_permission_check():
    request = make_request(is_public_resource=True)
    enterprise = make_enterprise(fine_grained_access="ALLOW_ORGS_CONFIGURE",
                                 organization_access="RESTRICT")
    credential = make_credential(permissions=frozenset())
    decisions = evaluate(request=request, enterprise=enterprise, credential=credential)
    assert decisions[-1].reason_code == "G1_IPL_PAT_PERMISSION_EXCESS"


def test_policy_requires_timezone_aware_runtime_clock():
    evaluator = Gate1Evaluator(Gate1Policy(version="v1"), clock=lambda: datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluator.evaluate(make_request(), principal=make_principal(),
                           credential=make_credential(), enterprise_pat_policy=make_enterprise())
