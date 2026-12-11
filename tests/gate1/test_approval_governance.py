import pytest
from tests.gate1.policy_reference import pat_approval

CASES=[
("FINE_GRAINED_PAT","REQUIRE_APPROVAL","REQUIRE_ADMIN_APPROVAL","PENDING","PRIVATE",False,True,("DENY","G1_GHE_APPROVAL_PENDING"),"TC-G1-43"),
("FINE_GRAINED_PAT","REQUIRE_APPROVAL","REQUIRE_ADMIN_APPROVAL","APPROVED","PRIVATE",False,True,("ALLOW","G1_GHE_APPROVAL_APPROVED"),"TC-G1-44"),
("FINE_GRAINED_PAT","DISABLE_APPROVAL","UNKNOWN","PENDING","PRIVATE",False,True,("ALLOW","G1_GHE_APPROVAL_DISABLED_BY_ENTERPRISE"),"TC-G1-45"),
("FINE_GRAINED_PAT","ALLOW_ORGS_TO_CONFIGURE","REQUIRE_ADMIN_APPROVAL","PENDING","PRIVATE",False,True,("DENY","G1_GHE_APPROVAL_PENDING"),"TC-G1-46"),
("FINE_GRAINED_PAT","ALLOW_ORGS_TO_CONFIGURE","DO_NOT_REQUIRE_APPROVAL","PENDING","PRIVATE",False,True,("ALLOW","G1_GHE_APPROVAL_NOT_REQUIRED"),"TC-G1-47"),
("FINE_GRAINED_PAT","REQUIRE_APPROVAL","REQUIRE_ADMIN_APPROVAL","PENDING","PUBLIC",False,True,("ALLOW","G1_GHE_APPROVAL_PUBLIC_RESOURCE_EXCEPTION"),"TC-G1-48"),
("CLASSIC_PAT","NOT_APPLICABLE","NOT_APPLICABLE","NOT_APPLICABLE","PRIVATE",False,True,("NOT_APPLICABLE","G1_GHE_APPROVAL_NOT_APPLICABLE_CLASSIC"),"TC-G1-49"),
("FINE_GRAINED_PAT","ALLOW_ORGS_TO_CONFIGURE","REQUIRE_ADMIN_APPROVAL","PENDING","PRIVATE",True,True,("ALLOW","G1_GHE_APPROVAL_OWNER_AUTO_APPROVED"),"TC-G1-50")]
@pytest.mark.parametrize("kind,ent,org,status,vis,owner,verified,expected,test_id",CASES,ids=[c[-1] for c in CASES])
def test_fine_grained_approval_states_and_classic_na(kind,ent,org,status,vis,owner,verified,expected,test_id):
 assert pat_approval(kind,ent,org,status,vis,owner,verified)==expected

from tests.gate1.policy_reference import operation_approval

@pytest.mark.parametrize("status,verified,expected",[
    ("PENDING",True,("DENY","G1_GHE_APPROVAL_PENDING")),
    ("UNVERIFIED",True,("DENY","G1_GHE_APPROVAL_UNVERIFIED")),
],ids=["TC-G1-19","TC-G1-20"])
def test_github_enterprise_approval_pending_and_unverified(status,verified,expected):
    assert pat_approval("FINE_GRAINED_PAT","REQUIRE_APPROVAL","REQUIRE_ADMIN_APPROVAL",status,verified=verified)==expected

@pytest.mark.parametrize("kwargs,expected",[
    ({ "required":True, "status":"PENDING" },("ESCALATE","G1_IPL_APPROVAL_REQUIRED")),
    ({ "required":True, "status":"APPROVED", "approver_authorized":False },("DENY","G1_IPL_APPROVAL_AUTHORITY_DENIED")),
    ({ "required":True, "status":"APPROVED", "request_digest_matches":False },("DENY","G1_IPL_APPROVAL_BINDING_MISMATCH")),
    ({ "required":True, "status":"APPROVED", "replayed":True },("DENY","G1_IPL_APPROVAL_REPLAY_DETECTED")),
    ({ "required":True, "status":"APPROVED", "resource_matches":False },("DENY","G1_IPL_APPROVAL_BINDING_MISMATCH")),
],ids=["TC-G1-21","TC-G1-22","TC-G1-23","TC-G1-24","TC-G1-25"])
def test_ipl_operation_approval_is_independent_and_request_bound(kwargs,expected):
    assert operation_approval(**kwargs)==expected
