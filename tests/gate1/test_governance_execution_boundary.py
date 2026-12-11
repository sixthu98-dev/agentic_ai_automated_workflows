import pytest
from tests.gate1.policy_reference import execution_gate

@pytest.mark.parametrize("decision,expected",[
    ("DENY",("DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0)),
    ("ESCALATE",("DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0)),
],ids=["TC-G1-26-deny","TC-G1-26-escalate"])
def test_non_allow_never_resolves_secret_or_invokes_executor(decision,expected):
    assert execution_gate(decision)==expected

def test_modify_revalidates_before_modified_execution():
    original=execution_gate("MODIFY")
    modified=execution_gate("MODIFY",modify_revalidated=True,modified_decision="ALLOW")
    assert original==("MODIFY","G1_GOVERNANCE_MODIFY_REVALIDATION_REQUIRED",0,0,0)
    assert modified==("ALLOW","G1_GOVERNANCE_DECISION_ALLOW",1,1,1)

def test_wrong_response_resource_never_advances_state():
    assert execution_gate("ALLOW",response_resource_matches=False)==(
        "DENY","G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH",1,1,0
    )

def test_secret_material_blocks_execution_before_resolver():
    assert execution_gate("ALLOW",evidence_secret_free=False)==(
        "DENY","G1_EVIDENCE_SECRET_MATERIAL_REJECTED",0,0,0
    )

def test_executor_without_explicit_decision_allow_is_blocked():
    assert execution_gate("DENY",decision_present=False)==(
        "DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0
    )
