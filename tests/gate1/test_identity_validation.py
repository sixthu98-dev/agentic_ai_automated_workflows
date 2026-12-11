import pytest
from tests.gate1.policy_reference import identity

@pytest.mark.parametrize("ctx,gh,principal,caller,expected",[
 (True,True,"actor-1",None,("ALLOW","G1_IDENTITY_VERIFIED")),
 (False,True,"actor-1",None,("DENY","G1_IDENTITY_CONTEXT_MISSING")),
 (True,False,"actor-1",None,("DENY","G1_IDENTITY_EVIDENCE_UNVERIFIED")),
 (True,True,"actor-1","forged",("WARN","G1_IDENTITY_CALLER_ASSERTION_IGNORED")),
],ids=["TC-G1-01","TC-G1-10","TC-G1-11","TC-G1-12"])
def test_identity_policy_contract(ctx,gh,principal,caller,expected):
 assert identity(ctx,gh,principal,caller)==expected

from tests.gate1.policy_reference import github_credential

@pytest.mark.parametrize("valid,expected",[
    (True,("ALLOW","G1_GHE_CREDENTIAL_VALID")),
    (False,("DENY","G1_GHE_CREDENTIAL_INVALID")),
],ids=["TC-G1-02","TC-G1-03"])
def test_github_actor_credential_result_is_separate_from_ipl_identity(valid,expected):
    assert github_credential(valid)==expected
