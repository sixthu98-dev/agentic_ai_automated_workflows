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
