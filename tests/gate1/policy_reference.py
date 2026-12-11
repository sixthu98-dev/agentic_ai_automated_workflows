"""Reference decision-table evaluators for tests only; no credentials or API calls."""
from datetime import datetime, timezone

def _dt(v):
    try: return datetime.fromisoformat(v.replace("Z","+00:00")).astimezone(timezone.utc) if isinstance(v,str) else None
    except ValueError: return None

def identity(context, github, principal, caller=None):
    if not context: return "DENY","G1_IDENTITY_CONTEXT_MISSING"
    if not github or not principal: return "DENY","G1_IDENTITY_EVIDENCE_UNVERIFIED"
    if caller and caller != principal: return "WARN","G1_IDENTITY_CALLER_ASSERTION_IGNORED"
    return "ALLOW","G1_IDENTITY_VERIFIED"

def pat_access(kind, enterprise, organization, visibility, verified=True):
    if kind not in ("FINE_GRAINED_PAT","CLASSIC_PAT"): return "DENY","G1_IPL_PAT_TYPE_BLOCKED"
    if visibility=="PUBLIC": return "ALLOW","G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION"
    if visibility!="PRIVATE": return "DENY","G1_GHE_PAT_POLICY_UNVERIFIED"
    if not verified: return "DENY","G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT"
    if enterprise=="RESTRICT": return "DENY","G1_GHE_PAT_ACCESS_RESTRICTED"
    if enterprise=="ALLOW": return "ALLOW","G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED"
    if enterprise=="ALLOW_ORGS_CONFIGURE":
        if organization=="RESTRICT": return "DENY","G1_GHE_PAT_ORG_POLICY_RESTRICTED"
        if organization=="ALLOW": return "ALLOW","G1_GHE_PAT_ORG_POLICY_ALLOWED"
    return "DENY","G1_GHE_PAT_POLICY_UNVERIFIED"

def pat_approval(kind, enterprise, organization, status, visibility="PRIVATE", owner_created=False, verified=True):
    if kind=="CLASSIC_PAT": return "NOT_APPLICABLE","G1_GHE_APPROVAL_NOT_APPLICABLE_CLASSIC"
    if kind!="FINE_GRAINED_PAT" or not verified or status=="UNVERIFIED":
        return "DENY","G1_GHE_APPROVAL_UNVERIFIED"
    if visibility=="PUBLIC": return "ALLOW","G1_GHE_APPROVAL_PUBLIC_RESOURCE_EXCEPTION"
    if enterprise=="DISABLE_APPROVAL": return "ALLOW","G1_GHE_APPROVAL_DISABLED_BY_ENTERPRISE"
    if enterprise=="REQUIRE_APPROVAL":
        return ("ALLOW","G1_GHE_APPROVAL_APPROVED") if status=="APPROVED" else ("DENY","G1_GHE_APPROVAL_PENDING" if status=="PENDING" else "G1_GHE_APPROVAL_REQUIRED")
    if enterprise=="ALLOW_ORGS_TO_CONFIGURE":
        if owner_created: return "ALLOW","G1_GHE_APPROVAL_OWNER_AUTO_APPROVED"
        if organization=="DO_NOT_REQUIRE_APPROVAL": return "ALLOW","G1_GHE_APPROVAL_NOT_REQUIRED"
        if organization=="REQUIRE_ADMIN_APPROVAL":
            return ("ALLOW","G1_GHE_APPROVAL_APPROVED") if status=="APPROVED" else ("DENY","G1_GHE_APPROVAL_PENDING" if status=="PENDING" else "G1_GHE_APPROVAL_REQUIRED")
    return "DENY","G1_GHE_APPROVAL_UNVERIFIED"

def pat_lifecycle(kind, created, expiry, now, enterprise_max=None, ipl_max=None,
                  expiry_required=True, warning_days=7, audit_persisted=True):
    c,n,e=_dt(created),_dt(now),_dt(expiry)
    if not c or not n or (expiry is not None and not e):
        return "DENY","G1_PAT_LIFECYCLE_EXPIRY_INVALID"
    if kind not in ("FINE_GRAINED_PAT","CLASSIC_PAT"):
        return "DENY","G1_IPL_PAT_TYPE_BLOCKED"
    if not audit_persisted:
        return "DENY","G1_PAT_LIFECYCLE_AUDIT_FAILED"
    if ipl_max is not None and (n-c).total_seconds()>ipl_max*86400:
        return "DENY","G1_IPL_PAT_MAX_AGE_EXCEEDED"
    if e and e<=n:
        return "DENY","G1_PAT_LIFECYCLE_EXPIRED"
    maximum=enterprise_max if enterprise_max is not None else (366 if kind=="FINE_GRAINED_PAT" else None)
    if kind=="CLASSIC_PAT" and expiry is None and maximum is None and not expiry_required:
        return "ALLOW","G1_PAT_LIFECYCLE_NO_DEFAULT_EXPIRY"
    if expiry is None:
        return "DENY","G1_PAT_LIFECYCLE_EXPIRY_MISSING"
    if maximum is not None and (e-c).total_seconds()>maximum*86400:
        return "DENY","G1_PAT_LIFECYCLE_DEFAULT_MAX_AGE_EXCEEDED" if kind=="FINE_GRAINED_PAT" and enterprise_max is None else "G1_PAT_LIFECYCLE_ENTERPRISE_MAX_AGE_EXCEEDED"
    remaining=(e-n).total_seconds()
    if warning_days is not None and 0 < remaining <= warning_days*86400:
        return "WARN","G1_PAT_LIFECYCLE_NEAR_EXPIRY"
    return "ALLOW","G1_PAT_LIFECYCLE_EXPIRY_VALID"

def app_expiry(expiry, now, source):
    e,n=_dt(expiry),_dt(now)
    if source!="APP_TOKEN_CREATE_RESPONSE" or not e or not n: return "DENY","G1_APP_TOKEN_EXPIRY_MISSING"
    if e<=n: return "DENY","G1_APP_TOKEN_EXPIRED"
    return "ALLOW","G1_APP_TOKEN_EXPIRY_VALID"

def resource_scope(cred_principal, principal, evidence_repo, target_repo, operation, permissions):
    if not cred_principal or cred_principal!=principal: return "DENY","G1_RESOURCE_SCOPE_MISMATCH"
    if not evidence_repo or evidence_repo!=target_repo: return "DENY","G1_RESOURCE_REPOSITORY_ID_MISMATCH"
    if operation not in (permissions or []): return "DENY","G1_CREDENTIAL_PERMISSION_UNVERIFIED"
    return "ALLOW","G1_RESOURCE_SCOPE_VALID"

def github_credential(valid):
    return ("ALLOW","G1_GHE_CREDENTIAL_VALID") if valid else ("DENY","G1_GHE_CREDENTIAL_INVALID")

def pat_permission(credential_type, granted_permissions, required_permissions):
    if credential_type not in ("FINE_GRAINED_PAT","CLASSIC_PAT"):
        return "DENY","G1_IPL_PAT_TYPE_BLOCKED"
    if not set(required_permissions).issubset(set(granted_permissions or [])):
        return "DENY","G1_IPL_PAT_PERMISSION_EXCESS"
    return "ALLOW","G1_IPL_PAT_PERMISSION_VALID"

def credential_type_check(credential_type):
    if credential_type not in ("FINE_GRAINED_PAT","CLASSIC_PAT","GITHUB_APP_INSTALLATION_TOKEN"):
        return "DENY","G1_CREDENTIAL_TYPE_UNSUPPORTED"
    return "ALLOW","G1_CREDENTIAL_TYPE_SUPPORTED"

def operation_approval(required, status, approver_authorized=True, request_digest_matches=True,
                       resource_matches=True, replayed=False, expired=False):
    if not required:
        return "ALLOW","G1_IPL_APPROVAL_NOT_REQUIRED"
    if not approver_authorized:
        return "DENY","G1_IPL_APPROVAL_AUTHORITY_DENIED"
    if not request_digest_matches or not resource_matches:
        return "DENY","G1_IPL_APPROVAL_BINDING_MISMATCH"
    if replayed:
        return "DENY","G1_IPL_APPROVAL_REPLAY_DETECTED"
    if expired or status in ("EXPIRED","REVOKED"):
        return "DENY","G1_IPL_APPROVAL_EXPIRED"
    if status=="APPROVED":
        return "ALLOW","G1_IPL_APPROVAL_GRANTED"
    if status in ("PENDING","MISSING","UNVERIFIED"):
        return "ESCALATE","G1_IPL_APPROVAL_REQUIRED"
    return "DENY","G1_IPL_APPROVAL_BINDING_MISMATCH"

def execution_gate(decision, decision_present=True, decision_schema_valid=True,
                   modify_revalidated=False, modified_decision=None,
                   response_resource_matches=True, evidence_secret_free=True):
    if not evidence_secret_free:
        return "DENY","G1_EVIDENCE_SECRET_MATERIAL_REJECTED",0,0,0
    if not decision_schema_valid:
        return "DENY","G1_EVIDENCE_SCHEMA_INVALID",0,0,0
    if not decision_present:
        return "DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0
    if decision=="MODIFY":
        if not modify_revalidated:
            return "MODIFY","G1_GOVERNANCE_MODIFY_REVALIDATION_REQUIRED",0,0,0
        if modified_decision!="ALLOW":
            return "DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0
        decision=modified_decision
    if decision!="ALLOW":
        return "DENY","G1_GOVERNANCE_DECISION_NOT_ALLOW",0,0,0
    if not response_resource_matches:
        return "DENY","G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH",1,1,0
    return "ALLOW","G1_GOVERNANCE_DECISION_ALLOW",1,1,1
