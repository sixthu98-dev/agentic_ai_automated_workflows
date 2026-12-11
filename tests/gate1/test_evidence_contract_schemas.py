import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator, FormatChecker

SCHEMA=json.loads((Path(__file__).resolve().parents[2]/"schemas/gate1-evidence.schema.json").read_text())
Draft202012Validator.check_schema(SCHEMA)
def valid(name,value): Draft202012Validator(SCHEMA["$defs"][name],format_checker=FormatChecker()).validate(value)
def base(module="G1-M02",control=None,domain="GITHUB_ENTERPRISE",reason="G1_GHE_CREDENTIAL_VALID"):
 return {"module_id":module,"control_id":control,"policy_domain":domain,"policy_id":"policy-1","policy_version":"1.1.0","reason_code":reason,"request_sha256":"a"*64,"principal_ref":"principal-1","resource_ref":"repo:1","trace_id":"trace-1","source_ref":"source-1"}

def test_credential_metadata_supports_pat_subtypes_and_app_without_pat_subtype():
 common={"credential_id":"cred-1","owner":"owner","repository_scope":[],"purpose":"test","created_at":"2026-01-01T00:00:00Z","metadata_version":"1.1.0"}
 for kind,subtype in [("FINE_GRAINED_PAT","FINE_GRAINED"),("CLASSIC_PAT","CLASSIC"),("GITHUB_APP_INSTALLATION_TOKEN",None)]:
  valid("CredentialMetadata",{**common,"credential_type":kind,"pat_subtype":subtype})

def test_metadata_rejects_secret_fields():
 value={"credential_id":"cred","credential_type":"CLASSIC_PAT","pat_subtype":"CLASSIC","owner":"owner","repository_scope":[],"purpose":"test","created_at":"2026-01-01T00:00:00Z","metadata_version":"1.1.0","token":"not-allowed"}
 with pytest.raises(Exception): valid("CredentialMetadata",value)

def test_credential_evidence_requires_module_or_shared_control():
 v={**base(),"evidence_id":"ev-1","credential_id":"cred-1","credential_type":"FINE_GRAINED_PAT","pat_subtype":"FINE_GRAINED","verification_status":"VERIFIED","owner":"owner","repository_scope":[],"permissions":["contents:read"],"actor_authorized":True,"created_at":"2026-01-01T00:00:00Z","expires_at":"2026-12-31T00:00:00Z","observed_at":"2026-06-01T00:00:00Z","evidence_source":"github-api","verifier_id":"verifier"}
 valid("CredentialEvidence",v)
 with pytest.raises(Exception): valid("CredentialEvidence",{**v,"module_id":None,"control_id":None})

def test_authorization_decision_requires_binding_policy_and_reason_fields():
 v={**base(),"decision_id":"d-1","request_id":"r-1","outcome":"DENY","evaluated_at":"2026-06-01T00:00:00Z","evidence_refs":["ev-1"]}
 valid("AuthorizationDecision",v)
 with pytest.raises(Exception): valid("AuthorizationDecision",{k:x for k,x in v.items() if k!="reason_code"})

def test_gitHub_enterprise_and_ipl_approval_evidence_cannot_be_interchanged():
 gh={"approval_evidence_id":"gh-1","credential_type":"FINE_GRAINED_PAT","pat_subtype":"FINE_GRAINED","module_id":"G1-M04","control_id":None,"policy_domain":"GITHUB_ENTERPRISE","enterprise_approval_mode":"REQUIRE_APPROVAL","organization_approval_mode":"REQUIRE_ADMIN_APPROVAL","approval_status":"APPROVED","resource_visibility":"PRIVATE","requester_ref":"p1","approver_ref":"p2","policy_id":"ghe-approval","policy_version":"1.1.0","reason_code":"G1_GHE_APPROVAL_APPROVED","request_sha256":"b"*64,"issued_at":"2026-06-01T00:00:00Z","expires_at":"2026-06-02T00:00:00Z","trace_id":"trace-1","source_ref":"github"}
 valid("GitHubPatApprovalEvidence",gh)
 ipl={"approval_evidence_id":"ipl-1","module_id":"G1-M04","control_id":None,"policy_domain":"IPL_INTERNAL","approval_status":"APPROVED","requester_ref":"p1","approver_ref":"human-1","operation_id":"github.repo.write","resource_ref":"repo:1","request_sha256":"c"*64,"policy_id":"ipl-approval","policy_version":"1.1.0","reason_code":"G1_IPL_APPROVAL_REQUIRED","approval_id":"a-1","replay_nonce":"nonce-1","issued_at":"2026-06-01T00:00:00Z","expires_at":"2026-06-01T01:00:00Z","trace_id":"trace-1","source_ref":"ipl"}
 valid("IplOperationApprovalEvidence",ipl)
 with pytest.raises(Exception): valid("IplOperationApprovalEvidence",{**ipl,"policy_domain":"GITHUB_ENTERPRISE"})


def test_pat_lifecycle_schema_distinguishes_subtypes_and_policy_maximum():
 value={
  "evidence_id":"pat-life-1","credential_type":"FINE_GRAINED_PAT","pat_subtype":"FINE_GRAINED",
  "module_id":"G1-M03","control_id":None,"policy_domain":"GITHUB_ENTERPRISE",
  "created_at":"2026-01-01T00:00:00Z","expires_at":"2027-01-02T00:00:00Z",
  "expiry_source":"GITHUB_PAT_EXPIRY_EVIDENCE","enterprise_max_lifetime_days":366,
  "ipl_max_age_days":None,"decision":"ALLOW","reason_code":"G1_PAT_LIFECYCLE_EXPIRY_VALID",
  "policy_id":"ghe-pat-lifecycle","policy_version":"1.1.0","observed_at":"2026-06-01T00:00:00Z",
  "request_sha256":"f"*64,"principal_ref":"p1","resource_ref":"repo:1",
  "trace_id":"trace-1","source_ref":"github-pat-expiry-evidence"
 }
 valid("PatLifecycleEvidence",value)
 with pytest.raises(Exception):
  valid("PatLifecycleEvidence",{**value,"credential_type":"GITHUB_APP_INSTALLATION_TOKEN","pat_subtype":None})
 
def test_pat_access_policy_and_app_lifecycle_are_type_specific():
 access={"evidence_id":"e1","credential_type":"FINE_GRAINED_PAT","pat_subtype":"FINE_GRAINED","module_id":"G1-M02","control_id":None,"policy_domain":"GITHUB_ENTERPRISE","enterprise_access_mode":"ALLOW_ORGS_CONFIGURE","organization_access_mode":"RESTRICT","resource_visibility":"PRIVATE","decision":"DENY","reason_code":"G1_GHE_PAT_ORG_POLICY_RESTRICTED","policy_id":"ghe","policy_version":"1.1.0","observed_at":"2026-06-01T00:00:00Z","request_sha256":"d"*64,"principal_ref":"p1","resource_ref":"repo:1","trace_id":"trace-1","source_ref":"snapshot"}
 valid("GitHubPatAccessPolicyEvidence",access)
 app={"evidence_id":"app-1","credential_type":"GITHUB_APP_INSTALLATION_TOKEN","module_id":None,"control_id":"G1-C01","policy_domain":"CROSS_CUTTING","installation_id":"inst-1","expires_at":"2026-06-02T00:00:00Z","expiry_source":"APP_TOKEN_CREATE_RESPONSE","decision":"ALLOW","reason_code":"G1_APP_TOKEN_EXPIRY_VALID","policy_id":"app","policy_version":"1.1.0","observed_at":"2026-06-01T00:00:00Z","request_sha256":"e"*64,"principal_ref":"p1","resource_ref":"installation:1","trace_id":"trace-1","source_ref":"token-create"}
 valid("AppInstallationTokenLifecycleEvidence",app)
