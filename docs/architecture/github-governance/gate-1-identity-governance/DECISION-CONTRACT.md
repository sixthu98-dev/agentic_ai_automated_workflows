# Gate 1 — Canonical Request and Decision Contract

- **Status:** Draft — proposed WP1 contract
- **Version:** 0.1.0
- **Serialization:** JSON-compatible, immutable logical records
- **Security posture:** Fail-closed
- **Note:** This is a design contract, not an implemented schema or API

## 1. Contract rules

1. Caller-controlled identity headers and request fields are untrusted input; they cannot establish the authenticated principal.
2. The principal is derived only from a trusted authentication context after successful verification.
3. Credential metadata, credential evidence, authorization decisions, execution results, and audit evidence are distinct records.
4. Raw PATs, installation tokens, App private keys, SCIM bearer tokens, and secret values MUST NOT appear in any serializable request, decision, or evidence record.
5. The exact repository owner and repository full name must agree with independently verified resource evidence.
6. An unknown operation, identity, scope, permission, or lifecycle value is denied.
7. Credential resolution and GitHub execution are forbidden until the system-wide IPL/Gateway decision is ALLOW.
8. A credential provider's local decision does not supersede IPL authority.
9. A response is not success until response identity and postconditions are validated.

## 2. Enumerations

```json
{
  "decision_outcome": ["ALLOW", "DENY", "MODIFY", "ESCALATE"],
  "verification_status": ["VERIFIED", "UNVERIFIED", "EXPIRED", "REJECTED"],
  "actor_type": ["USER", "BOT", "WORKLOAD"],
  "credential_type": ["github_pat", "github_app_private_key", "github_app_installation_token"],
  "pat_subtype": ["fine_grained", "classic"],
  "policy_domain": ["GITHUB_ENTERPRISE", "IPL_INTERNAL", "CROSS_CUTTING"],
  "api_type": ["REST", "GRAPHQL"],
  "resource_scope": ["repository", "organization", "account"]
}
```

Unknown enum values MUST be rejected. The credential type list reflects the repository's endpoint/credential contracts; it does not authorize every type for every operation.

## 3. Canonical GitHub operation request

```json
{
  "schema_version": "1.0.0",
  "request_id": "uuid",
  "actor_context_ref": "verified-auth-context-reference",
  "resource": {
    "owner": "owner-login",
    "repository_id": "immutable-repository-id",
    "repository_full_name": "owner/repository"
  },
  "operation": {
    "contract_id": "registered-endpoint-id",
    "api_type": "REST",
    "method_or_operation": "GET",
    "path_or_operation": "/repos/{owner}/{repo}/contents/{path}",
    "branch_or_ref": "optional-ref",
    "expected_sha": "optional-expected-sha",
    "payload_sha256": "optional-canonical-payload-digest"
  },
  "policy": {
    "policy_id": "github-identity-governance",
    "policy_version": "1.0.0"
  },
  "trace": {
    "traceparent": "W3C-traceparent",
    "tracestate_ref": "optional-tracestate-reference"
  },
  "created_at": "RFC3339 timestamp"
}
```

The example is illustrative. Fields marked optional by the operation contract may be omitted; required fields may not be null or blank. The repository ID is independently verified and must match the repository full name. The payload digest is computed over the canonical request payload; it is not a substitute for payload validation.

## 4. Verified principal evidence

```json
{
  "evidence_id": "uuid",
  "verification_status": "VERIFIED",
  "principal": {
    "subject": "verified-subject",
    "actor_type": "USER",
    "login": "verified-login"
  },
  "issuer": "trusted-issuer",
  "audience": "approved-runtime-audience",
  "tenant_or_enterprise_ref": "verified-scope-reference",
  "authenticated_at": "RFC3339 timestamp",
  "verified_at": "RFC3339 timestamp",
  "verifier_id": "trusted-verifier-id",
  "evidence_source": "identity-provider-or-github-verification"
}
```

This record must be produced by a trusted verifier, not copied from caller-provided headers. A GitHub App bot identity and a human user identity must remain distinguishable.

## 5. Credential metadata and credential evidence

### 5.1 Credential metadata — non-secret

```json
{
  "credential_id": "opaque-credential-id",
  "credential_type": "github_pat",
  "owner": "owner-login",
  "repository": "owner/repository",
  "purpose": "declared-purpose"
}
```

This follows the current `CredentialMetadata` interface in `integrations/secrets/linux_secret_service.py`. It contains no secret bytes.

### 5.2 Credential evidence — verified separately

```json
{
  "evidence_id": "uuid",
  "verification_status": "VERIFIED",
  "credential_id": "opaque-credential-id",
  "principal_ref": "verified-principal-evidence-id",
  "owner": "owner-login",
  "repository": "owner/repository",
  "permissions": ["contents:read"],
  "actor_authorized": true,
  "issued_at": "RFC3339 timestamp",
  "expires_at": "RFC3339 timestamp",
  "observed_at": "RFC3339 timestamp",
  "evidence_source": "verified-github-permission-check",
  "verifier_id": "trusted-verifier-id"
}
```

The exact GitHub permission evidence source and expiry header mapping require verification against the selected GitHub hosting/API contract. Do not synthesize permission or expiry evidence from metadata.

## 6. Authorization decision

```json
{
  "decision_id": "uuid",
  "request_id": "uuid",
  "request_sha256": "canonical-request-digest",
  "outcome": "DENY",
  "reason_code": "IDENTITY_EVIDENCE_UNVERIFIED",
  "reason": "Principal evidence is not verified",
  "policy_id": "github-identity-governance",
  "policy_version": "1.0.0",
  "evaluated_at": "RFC3339 timestamp",
  "evidence_refs": ["evidence-id"]
}
```

- **ALLOW:** all required preconditions passed; Gateway may proceed to credential resolution.
- **DENY:** operation is blocked.
- **MODIFY:** only a documented, narrowed request may be proposed; the modified request must be revalidated and re-evaluated from the beginning.
- **ESCALATE:** execution is paused for an authorized human or higher-level policy decision; no credential resolution or external operation occurs.

## 7. Execution result and post-execution evidence

```json
{
  "execution_id": "uuid",
  "request_id": "uuid",
  "decision_id": "uuid",
  "status": "SUCCEEDED",
  "http_status": 200,
  "resource": {
    "repository_id": "immutable-repository-id",
    "repository_full_name": "owner/repository"
  },
  "result_ref": "non-secret-result-reference",
  "returned_ref": "optional-ref",
  "returned_sha": "optional-sha",
  "response_validated": true,
  "postcondition_validated": true,
  "completed_at": "RFC3339 timestamp"
}
```

Transport success alone is not business-operation success. The response validator must verify the target resource, response schema, expected ref/SHA, and operation-specific postcondition before state advancement.

## 8. Canonical Gate 1 evaluation sequence

The four primary modules and shared G1-C01 control follow CANONICAL-MODULE-MAP.md. Every decision MUST be attributable to a policy owner and domain.

    REQUEST
      |
      v
    Validate schema + registered operation + trace context
      |
      v
    Verify trusted authentication context
      |
      v
    G1-M01 Identity Validation
      |
      v
    G1-M02 PAT Access Restriction (PATs only)
      |-- GitHub Enterprise policy result
      |-- IPL internal PAT policy result
      |
      v
    G1-C01 Credential & Resource Scope Binding
      |-- PAT permission/resource grant
      |-- GitHub App installation repository selection
      |
      v
    G1-M03 PAT Lifecycle Governance (PATs only)
      |-- App token expires_at handled by App credential adapter
      |
      v
    G1-M04 Approval Governance (where applicable)
      |-- GitHub Fine-grained PAT approval
      |-- IPL operation approval
      |
      v
    Aggregate Gate 1 evidence + final IPL/Gateway decision
      |-- DENY / ESCALATE --> STOP; resolver=0; executor=0
      |-- MODIFY ----------> rebuild request; restart every applicable check
      |-- ALLOW -----------> resolve credential; execute registered operation
      |
      v
    Validate response identity + postconditions + evidence
      |
      v
    State update + audit persistence

The system-wide IPL remains the authority for the final ALLOW/DENY/MODIFY/ESCALATE decision. Gate 1 supplies domain evidence; it does not replace IPL or the Tool Governance Gateway.

## 9. Canonical reason-code registry

Reason codes are stable identifiers. Policy domain and owning module/control MUST be recorded with every decision.

| Reason code | Owner / domain | Meaning | Default outcome |
|---|---|---|---|
| G1_IDENTITY_CONTEXT_MISSING | G1-M01 / IPL_INTERNAL | Trusted context absent | DENY |
| G1_IDENTITY_EVIDENCE_UNVERIFIED | G1-M01 / IPL_INTERNAL | Principal evidence not verified | DENY |
| G1_IDENTITY_EVIDENCE_EXPIRED | G1-M01 / IPL_INTERNAL | Authentication evidence stale/expired | DENY |
| G1_IDENTITY_SCOPE_MISMATCH | G1-M01 / IPL_INTERNAL | Issuer, audience, tenant or workload scope mismatch | DENY |
| G1_IDENTITY_CALLER_ASSERTION_IGNORED | G1-M01 / IPL_INTERNAL | Caller principal assertion ignored; verified identity remains authoritative | WARN / policy-defined |
| G1_GITHUB_CREDENTIAL_INVALID | G1-M01 / GITHUB_ENTERPRISE | GitHub rejected or revoked credential | DENY |
| G1_GHE_PAT_ACCESS_RESTRICTED | G1-M02 / GITHUB_ENTERPRISE | Enterprise PAT policy blocks access | DENY |
| G1_GHE_PAT_POLICY_UNVERIFIED | G1-M02 / GITHUB_ENTERPRISE | Enterprise policy could not be verified | DENY |
| G1_IPL_PAT_TYPE_BLOCKED | G1-M02 / IPL_INTERNAL | PAT subtype blocked by IPL | DENY |
| G1_IPL_PAT_PERMISSION_EXCESS | G1-M02 / IPL_INTERNAL | PAT permission exceeds IPL policy | DENY |
| G1_CREDENTIAL_TYPE_UNSUPPORTED | G1-C01 / CROSS_CUTTING | Credential type unknown/unsupported | DENY |
| G1_CREDENTIAL_PERMISSION_UNVERIFIED | G1-C01 / CROSS_CUTTING | Permission evidence missing/unverified | DENY |
| G1_RESOURCE_SCOPE_MISMATCH | G1-C01 / CROSS_CUTTING | Credential scope does not match target | DENY |
| G1_RESOURCE_REPOSITORY_ID_MISMATCH | G1-C01 / CROSS_CUTTING | Repository ID/name mismatch | DENY |
| G1_RESOURCE_INSTALLATION_REPOSITORY_NOT_GRANTED | G1-C01 / CROSS_CUTTING | App installation does not grant target repository | DENY |
| G1_PAT_LIFECYCLE_EXPIRY_MISSING | G1-M03 / GITHUB_ENTERPRISE | PAT expiry evidence missing | DENY |
| G1_PAT_LIFECYCLE_EXPIRY_INVALID | G1-M03 / GITHUB_ENTERPRISE | PAT expiry evidence malformed | DENY |
| G1_PAT_LIFECYCLE_EXPIRED | G1-M03 / GITHUB_ENTERPRISE | PAT expired | DENY |
| G1_IPL_PAT_MAX_AGE_EXCEEDED | G1-M03 / IPL_INTERNAL | IPL PAT maximum age exceeded | DENY |
| G1_PAT_LIFECYCLE_NEAR_EXPIRY | G1-M03 / IPL_INTERNAL | PAT within configured warning threshold | WARN; ALLOW only if all checks pass |
| G1_PAT_LIFECYCLE_AUDIT_FAILED | G1-M03 / IPL_INTERNAL | Mandatory lifecycle audit failed | DENY |
| G1_GHE_APPROVAL_REQUIRED | G1-M04 / GITHUB_ENTERPRISE | GitHub Fine-grained PAT approval required | DENY / pending |
| G1_GHE_APPROVAL_PENDING | G1-M04 / GITHUB_ENTERPRISE | GitHub PAT approval pending | DENY / pending |
| G1_GHE_APPROVAL_UNVERIFIED | G1-M04 / GITHUB_ENTERPRISE | GitHub PAT approval state unverified | DENY |
| G1_IPL_APPROVAL_REQUIRED | G1-M04 / IPL_INTERNAL | Operation requires IPL human approval | ESCALATE / pending |
| G1_IPL_APPROVAL_AUTHORITY_DENIED | G1-M04 / IPL_INTERNAL | Approver lacks required authority | DENY |
| G1_IPL_APPROVAL_BINDING_MISMATCH | G1-M04 / IPL_INTERNAL | Approval bound to another request/resource/action | DENY |
| G1_IPL_APPROVAL_EXPIRED | G1-M04 / IPL_INTERNAL | Approval expired/revoked | DENY |
| G1_IPL_APPROVAL_REPLAY_DETECTED | G1-M04 / IPL_INTERNAL | Approval identifier replayed | DENY |
| G1_OPERATION_NOT_REGISTERED | Cross-module / IPL_INTERNAL | Operation lacks registered contract | DENY |
| G1_GOVERNANCE_DECISION_NOT_ALLOW | Cross-module / IPL_INTERNAL | Final IPL/Gateway decision is not ALLOW | DENY / ESCALATE |
| G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH | Cross-module / CROSS_CUTTING | Response identifies another resource | DENY; no state advance |
| G1_EVIDENCE_AUDIT_PERSISTENCE_FAILED | Cross-module / CROSS_CUTTING | Mandatory evidence persistence failed | DENY |

A WARN outcome such as near-expiry is not a permission grant. Access may proceed only when all mandatory controls and the final IPL/Gateway decision allow it.

## 10. Integrity, privacy, and persistence

- Canonicalize records before digest/signature operations using the repository's approved canonicalization policy.
- Bind evidence to request digest, policy version, repository identity, principal reference, verifier, timestamp, and trace reference.
- Persist only non-secret metadata and evidence references.
- Keep database as persistence substrate; do not conflate persisted records with Memory, Knowledge, Evidence, or live State.
- Apply retention and access controls to audit records; never include token values or private keys.


## 11. Policy ownership and credential-type evidence

| Control | External evidence owner | IPL internal evidence owner |
|---|---|---|
| G1-M02 PAT access | GitHub Enterprise PAT access policy and actual API authorization outcome | IPL PAT type/permission policy |
| G1-C01 resource binding | GitHub-verified repository permission and App installation repository selection | Canonical resource/operation policy and principal binding |
| G1-M03 PAT lifecycle | Authoritative PAT expiry evidence and Enterprise lifetime configuration | IPL maximum age, warning threshold and mandatory audit policy |
| G1-M04 approval | GitHub Fine-grained PAT approval state | IPL risk-based operation approval and verified human authority |

GitHub App installation-token expiry MUST be validated by its type-specific adapter using expires_at; the PAT expiry header is not an App token contract. Classic PAT GitHub approval is NOT_APPLICABLE. External and internal policy outcomes remain separate evidence records.

Every decision/evidence record MUST include module_id or control_id, policy_domain, policy_id, policy_version, reason_code, request_sha256, principal_ref, resource_ref, trace_id, and verifier/source provenance where applicable.
## 12. Normative JSON Schema contract — version 1.1.0

The machine-readable normative contract is `schemas/gate1-evidence.schema.json` (JSON Schema Draft 2020-12). CI validates schema syntax and representative records.

Credential Metadata, Credential Evidence, Authorization Decision, GitHub PAT Approval Evidence, IPL Operation Approval Evidence, GitHub PAT Access Policy Evidence, PAT Lifecycle Evidence, and App Installation Token Lifecycle Evidence have separate definitions. Decision/evidence records require both `module_id` and `control_id` fields, with exactly one non-null; `policy_domain`, stable `reason_code`, `policy_id`, `policy_version`, `request_sha256`, `principal_ref`, `resource_ref`, `trace_id`, `source_ref`, and timestamp are mandatory where defined. Extra unrecognized fields are rejected; raw secret material is never valid metadata.

### 12.1 Complete Authorization Decision example

```json
{
  "decision_id": "decision-001",
  "request_id": "request-001",
  "request_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "outcome": "DENY",
  "module_id": "G1-M02",
  "control_id": null,
  "policy_domain": "GITHUB_ENTERPRISE",
  "reason_code": "G1_GHE_PAT_ACCESS_RESTRICTED",
  "policy_id": "ghe-pat-access",
  "policy_version": "1.1.0",
  "principal_ref": "principal-evidence-001",
  "resource_ref": "repo:12345",
  "evaluated_at": "2026-06-01T00:00:00Z",
  "trace_id": "trace-001",
  "source_ref": "enterprise-policy-snapshot",
  "evidence_refs": ["credential-evidence-001", "pat-policy-evidence-001"]
}
```

### 12.2 Separate approval evidence contracts

GitHub PAT approval evidence is defined by `GitHubPatApprovalEvidence` with policy domain `GITHUB_ENTERPRISE`, token subtype, Enterprise and Organization approval modes, public/private resource visibility, approval status, and source provenance.

IPL operation approval evidence is defined by `IplOperationApprovalEvidence` with policy domain `IPL_INTERNAL`, requester, approver, registered operation, resource, request digest, approval ID, replay nonce, policy version, issue/expiry, and trace reference. One approval record cannot satisfy the other policy domain.

Classic PAT GitHub approval uses `NOT_APPLICABLE`; this does not bypass PAT access restriction. App installation-token lifecycle uses its own schema definition and token creation `expires_at`.

### 12.3 Reason registry reconciliation

New stable reason codes are registered in both CANONICAL-MODULE-MAP.md and this contract: `G1_IDENTITY_VERIFIED`, `G1_GHE_CREDENTIAL_VALID`, `G1_GHE_CREDENTIAL_INVALID`, `G1_GHE_PAT_POLICY_VERIFICATION_TIMEOUT`, `G1_GHE_PAT_ENTERPRISE_OVERRIDE_ALLOWED`, `G1_GHE_PAT_ORG_POLICY_ALLOWED`, `G1_GHE_PAT_ORG_POLICY_RESTRICTED`, `G1_GHE_PAT_PUBLIC_RESOURCE_EXCEPTION`, `G1_GHE_APPROVAL_APPROVED`, `G1_GHE_APPROVAL_DISABLED_BY_ENTERPRISE`, `G1_GHE_APPROVAL_NOT_REQUIRED`, `G1_GHE_APPROVAL_PUBLIC_RESOURCE_EXCEPTION`, `G1_GHE_APPROVAL_NOT_APPLICABLE_CLASSIC`, `G1_GHE_APPROVAL_OWNER_AUTO_APPROVED`, `G1_PAT_LIFECYCLE_EXPIRY_VALID`, `G1_PAT_LIFECYCLE_DEFAULT_MAX_AGE_EXCEEDED`, `G1_PAT_LIFECYCLE_ENTERPRISE_MAX_AGE_EXCEEDED`, `G1_PAT_LIFECYCLE_NO_DEFAULT_EXPIRY`, `G1_APP_TOKEN_EXPIRY_VALID`, `G1_APP_TOKEN_EXPIRY_MISSING`, `G1_APP_TOKEN_EXPIRED`, `G1_RESOURCE_SCOPE_VALID`, `G1_GOVERNANCE_MODIFY_REVALIDATION_REQUIRED`, `G1_EVIDENCE_SECRET_MATERIAL_REJECTED`, `G1_EVIDENCE_SCHEMA_INVALID`, `G1_EVIDENCE_SCHEMA_VALID`. `G1_GITHUB_CREDENTIAL_INVALID` remains a recognized legacy identifier; new test cases use canonical `G1_GHE_CREDENTIAL_INVALID`. `G1_OPERATION_NOT_REGISTERED` remains a registered cross-module denial.
