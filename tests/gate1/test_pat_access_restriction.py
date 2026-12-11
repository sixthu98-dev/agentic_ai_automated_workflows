import pytest
from tests.gate1.policy_reference import pat_access

CASES=[
("FINE_GRAINED_PAT","RESTRICT","ALLOW","PRIVATE",True,("DENY","G1_GHE_PAT_ACCESS_RESTRICTED"),"TC-G1-31"),
("FINE_GRAINED_PAT","ALLOW","RESTRICT","PRIVATE",True,("ALLOW","G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED"),"TC-G1-32"),
("FINE_GRAINED_PAT","ALLOW_ORGS_CONFIGURE","RESTRICT","PRIVATE",True,("DENY","G1_GHE_PAT_ORG_POLICY_RESTRICTED"),"TC-G1-33"),
("FINE_GRAINED_PAT","ALLOW_ORGS_CONFIGURE","ALLOW","PRIVATE",True,("ALLOW","G1_GHE_PAT_ORG_POLICY_ALLOWED"),"TC-G1-34"),
("FINE_GRAINED_PAT","RESTRICT","RESTRICT","PUBLIC",True,("ALLOW","G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION"),"TC-G1-35"),
("FINE_GRAINED_PAT","ALLOW_ORGS_CONFIGURE","ALLOW","PRIVATE",False,("DENY","G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT"),"TC-G1-36"),
("CLASSIC_PAT","RESTRICT","ALLOW","PRIVATE",True,("DENY","G1_GHE_PAT_ACCESS_RESTRICTED"),"TC-G1-37"),
("CLASSIC_PAT","ALLOW","RESTRICT","PRIVATE",True,("ALLOW","G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED"),"TC-G1-38"),
("CLASSIC_PAT","ALLOW_ORGS_CONFIGURE","RESTRICT","PRIVATE",True,("DENY","G1_GHE_PAT_ORG_POLICY_RESTRICTED"),"TC-G1-39"),
("CLASSIC_PAT","ALLOW_ORGS_CONFIGURE","ALLOW","PRIVATE",True,("ALLOW","G1_GHE_PAT_ORG_POLICY_ALLOWED"),"TC-G1-40"),
("CLASSIC_PAT","RESTRICT","RESTRICT","PUBLIC",True,("ALLOW","G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION"),"TC-G1-41"),
("CLASSIC_PAT","ALLOW_ORGS_CONFIGURE","ALLOW","PRIVATE",False,("DENY","G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT"),"TC-G1-42")]
@pytest.mark.parametrize("kind,ent,org,vis,verified,expected,test_id",CASES,ids=[c[-1] for c in CASES])
def test_enterprise_pat_access_states(kind,ent,org,vis,verified,expected,test_id):
 assert pat_access(kind,ent,org,vis,verified)==expected

from tests.gate1.policy_reference import pat_permission

def test_github_enterprise_pat_restriction_denies_private_resource(TC_G1_04_expected=("DENY","G1_GHE_PAT_ACCESS_RESTRICTED")):
    assert pat_access("FINE_GRAINED_PAT","RESTRICT","ALLOW","PRIVATE",True)==TC_G1_04_expected

def test_ipl_pat_permission_excess_is_a_separate_internal_policy(TC_G1_05_expected=("DENY","G1_IPL_PAT_PERMISSION_EXCESS")):
    assert pat_permission("FINE_GRAINED_PAT",["contents:read"],["contents:write"])==TC_G1_05_expected
