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
    if kind!="FINE_GRAINED_PAT" or not verified: return "DENY","G1_GHE_APPROVAL_UNVERIFIED"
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

def pat_lifecycle(kind, created, expiry, now, enterprise_max=None, ipl_max=None):
    c,n,e=_dt(created),_dt(now),_dt(expiry)
    if not c or not n or (expiry is not None and not e): return "DENY","G1_PAT_LIFECYCLE_EXPIRY_INVALID"
    if kind not in ("FINE_GRAINED_PAT","CLASSIC_PAT"): return "DENY","G1_IPL_PAT_TYPE_BLOCKED"
    if ipl_max is not None and (n-c).total_seconds()>ipl_max*86400: return "DENY","G1_IPL_PAT_MAX_AGE_EXCEEDED"
    if e and e<=n: return "DENY","G1_PAT_LIFECYCLE_EXPIRED"
    maximum=enterprise_max if enterprise_max is not None else (366 if kind=="FINE_GRAINED_PAT" else None)
    if kind=="CLASSIC_PAT" and expiry is None and maximum is None: return "ALLOW","G1_PAT_LIFECYCLE_NO_DEFAULT_EXPIRY"
    if expiry is None: return "DENY","G1_PAT_LIFECYCLE_EXPIRY_MISSING"
    if maximum is not None and (e-c).total_seconds()>maximum*86400:
        return "DENY","G1_PAT_LIFECYCLE_DEFAULT_MAX_AGE_EXCEEDED" if kind=="FINE_GRAINED_PAT" and enterprise_max is None else "G1_PAT_LIFECYCLE_ENTERPRISE_MAX_AGE_EXCEEDED"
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
