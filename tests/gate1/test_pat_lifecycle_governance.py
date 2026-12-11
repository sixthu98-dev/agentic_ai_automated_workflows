import pytest
from tests.gate1.policy_reference import pat_lifecycle,app_expiry

@pytest.mark.parametrize("kind,created,expiry,now,ent,ipl,expected",[
("FINE_GRAINED_PAT","2026-01-01T00:00:00Z","2027-01-02T00:00:00Z","2026-01-02T00:00:00Z",None,None,("ALLOW","G1_PAT_LIFECYCLE_EXPIRY_VALID")),
("FINE_GRAINED_PAT","2026-01-01T00:00:00Z","2027-01-03T00:00:00Z","2026-01-02T00:00:00Z",None,None,("DENY","G1_PAT_LIFECYCLE_DEFAULT_MAX_AGE_EXCEEDED")),
("CLASSIC_PAT","2026-01-01T00:00:00Z",None,"2026-01-02T00:00:00Z",None,None,("ALLOW","G1_PAT_LIFECYCLE_NO_DEFAULT_EXPIRY")),
("CLASSIC_PAT","2026-01-01T00:00:00Z","2027-01-02T00:00:00Z","2026-01-02T00:00:00Z",365,None,("DENY","G1_PAT_LIFECYCLE_ENTERPRISE_MAX_AGE_EXCEEDED")),
("CLASSIC_PAT","2024-01-01T00:00:00Z","2027-12-31T00:00:00Z","2026-01-02T00:00:00Z",None,365,("DENY","G1_IPL_PAT_MAX_AGE_EXCEEDED"))],
ids=["TC-G1-51","TC-G1-52","TC-G1-53","TC-G1-54","TC-G1-55"])
def test_pat_type_lifecycle(kind,created,expiry,now,ent,ipl,expected):
 assert pat_lifecycle(kind,created,expiry,now,ent,ipl)==expected

@pytest.mark.parametrize("expiry,source,expected",[
("2026-12-12T00:00:00Z","APP_TOKEN_CREATE_RESPONSE",("ALLOW","G1_APP_TOKEN_EXPIRY_VALID")),
(None,"APP_TOKEN_CREATE_RESPONSE",("DENY","G1_APP_TOKEN_EXPIRY_MISSING")),
("2026-12-10T00:00:00Z","APP_TOKEN_CREATE_RESPONSE",("DENY","G1_APP_TOKEN_EXPIRED")),
("2026-12-12T00:00:00Z","PAT_EXPIRY_HEADER",("DENY","G1_APP_TOKEN_EXPIRY_MISSING"))],
ids=["TC-G1-56","TC-G1-57","TC-G1-58","reject-PAT-source"])
def test_app_token_expiry_adapter_is_not_pat_lifecycle(expiry,source,expected):
 assert app_expiry(expiry,"2026-12-11T00:00:00Z",source)==expected

@pytest.mark.parametrize("kind,created,expiry,now,expected",[
    ("FINE_GRAINED_PAT","2026-01-01T00:00:00Z",None,"2026-06-01T00:00:00Z",("DENY","G1_PAT_LIFECYCLE_EXPIRY_MISSING")),
],ids=["TC-G1-08"])
def test_fine_grained_pat_missing_expiry_fails_closed(kind,created,expiry,now,expected):
    assert pat_lifecycle(kind,created,expiry,now)==expected

@pytest.mark.parametrize("expiry,expected",[
    ("2026-12-16T00:00:00Z",("WARN","G1_PAT_LIFECYCLE_NEAR_EXPIRY")),
],ids=["TC-G1-09"])
def test_pat_near_expiry_is_warning_not_permission(expiry,expected):
    assert pat_lifecycle("FINE_GRAINED_PAT","2026-01-01T00:00:00Z",expiry,"2026-12-11T00:00:00Z")==expected

@pytest.mark.parametrize("expiry,expected,audit",[
    ("not-a-date",("DENY","G1_PAT_LIFECYCLE_EXPIRY_INVALID"),True),
    ("2027-01-02T00:00:00Z",("ALLOW","G1_PAT_LIFECYCLE_EXPIRY_VALID"),True),
    ("2027-01-02T00:00:00Z",("DENY","G1_PAT_LIFECYCLE_AUDIT_FAILED"),False),
],ids=["TC-G1-16","TC-G1-17","TC-G1-18"])
def test_pat_expiry_parser_and_mandatory_audit(expiry,expected,audit):
    assert pat_lifecycle("FINE_GRAINED_PAT","2026-01-01T00:00:00Z",expiry,"2026-01-02T00:00:00Z",audit_persisted=audit)==expected
