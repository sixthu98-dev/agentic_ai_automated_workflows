import pytest
from tests.gate1.policy_reference import resource_scope

@pytest.mark.parametrize("cred,principal,evidence,target,op,grants,expected",[
("p1","p1","r1","r1","contents:read",["contents:read"],("ALLOW","G1_RESOURCE_SCOPE_VALID")),
("p2","p1","r1","r1","contents:read",["contents:read"],("DENY","G1_RESOURCE_SCOPE_MISMATCH")),
("p1","p1","r1","r2","contents:read",["contents:read"],("DENY","G1_RESOURCE_REPOSITORY_ID_MISMATCH")),
("p1","p1","r1","r1","contents:write",["contents:read"],("DENY","G1_CREDENTIAL_PERMISSION_UNVERIFIED"))],
ids=["TC-G1-06-07","principal-binding","TC-G1-15","TC-G1-14"])
def test_cross_credential_resource_scope(cred,principal,evidence,target,op,grants,expected):
 assert resource_scope(cred,principal,evidence,target,op,grants)==expected

from tests.gate1.policy_reference import credential_type_check

def test_unsupported_credential_type_is_rejected_by_shared_control():
    assert credential_type_check("UNKNOWN_CREDENTIAL")==("DENY","G1_CREDENTIAL_TYPE_UNSUPPORTED")
