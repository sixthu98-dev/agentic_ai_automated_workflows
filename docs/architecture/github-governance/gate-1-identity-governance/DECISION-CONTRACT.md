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

## 8. Gate 1 decision sequence

```text
REQUEST
  |
  v
Validate schema + operation registry
  |
  v
Verify trusted principal evidence
  |
  v
G1-M01 identity
  |
  v
G1-M02 PAT / credential restriction
  |
  v
G1-M03 repository scope
  |
  v
G1-M04 token lifecycle
  |
  v
IPL + Gateway decision
  |-- DENY / ESCALATE --> STOP; no secret resolution
  |-- MODIFY ----------> rebuild request; restart validation
  |-- ALLOW -----------> resolve credential; execute registered operation
  |
  v
Validate response + evidence
  |
  v
State update + audit persistence
```

## 9. Reason-code baseline

| Reason code | Meaning | Default outcome |
|---|---|---|
| `IDENTITY_CONTEXT_MISSING` | Trusted authentication context is absent | DENY |
| `IDENTITY_EVIDENCE_UNVERIFIED` | Principal evidence is not verified | DENY |
| `IDENTITY_EVIDENCE_EXPIRED` | Authentication evidence is stale/expired | DENY |
| `IDENTITY_SCOPE_MISMATCH` | Issuer, audience, tenant, or workload scope mismatches | DENY |
| `CREDENTIAL_TYPE_BLOCKED` | Credential type violates policy | DENY |
| `CREDENTIAL_PERMISSION_EXCESS` | Credential exceeds allowed permission policy | DENY |
| `REPOSITORY_SCOPE_MISMATCH` | Verified repository differs from target | DENY |
| `TOKEN_EXPIRY_MISSING` | Expiry evidence is absent or unverifiable | DENY |
| `TOKEN_NEAR_EXPIRY` | Token is within configured warning threshold | ALLOW only if all other checks pass; emit warning |
| `OPERATION_NOT_REGISTERED` | Operation has no exact registered contract | DENY |
| `IPL_DECISION_NOT_ALLOW` | IPL did not return ALLOW | DENY / ESCALATE as decided |

## 10. Integrity, privacy, and persistence

- Canonicalize records before digest/signature operations using the repository's approved canonicalization policy.
- Bind evidence to request digest, policy version, repository identity, principal reference, verifier, timestamp, and trace reference.
- Persist only non-secret metadata and evidence references.
- Keep database as persistence substrate; do not conflate persisted records with Memory, Knowledge, Evidence, or live State.
- Apply retention and access controls to audit records; never include token values or private keys.
