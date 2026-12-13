# ADR-ANDROID-MCP-001: Android Device MCP Integration

- **Status:** PROPOSED — pending architecture review and formal approval
- **Version:** 1.0.0
- **Date:** 2026-12-14
- **Provider:** Google Android Management API
- **Provider MCP endpoint:** `https://androidmanagement.googleapis.com/mcp`
- **Transport:** Streamable HTTP
- **Target environment:** Staging
- **Management modes:** Work Profile and Fully Managed
- **Initial capability:** Read-only
- **Production authorization:** NOT GRANTED
- **Live device operations:** NOT AUTHORIZED

## 1. Context

The system requires a governed Android Enterprise integration for retrieving device inventory, management mode, policy metadata, and available compliance information for both Work Profile and Fully Managed devices.

The integration must preserve these architecture boundaries:

- **IPL** is the system-wide intelligence and governance substrate. It evaluates goals, context, policy, risk, and authorization; it is not an MCP server or an execution node.
- **Stateful Orchestrator** owns task and execution lifecycle, state transitions, retries, and reconciliation.
- **Tool Governance Gateway** authorizes every external MCP/API operation before execution and validates the operation boundary after execution.
- **Android Enterprise Connector** owns provider-specific authentication, MCP transport, resource scoping, normalization, and response validation.
- **Google Android Management API** remains the external device-management authority.
- **Database** is the persistence substrate for facts, events, state, evidence references, and audit records; it is not the system's intelligence or governance authority.

## 2. Decision

Use Google's official Android Device Management Remote MCP Server as the provider-side MCP endpoint, subject to Google's permissible-use eligibility and staging authorization gates.

Implement an internal **Android Enterprise Connector** as the governed integration boundary. Do not build a duplicate provider-side MCP server in Phase 1.

The internal connector must:

1. Authenticate to the provider using the supported OAuth 2.0 / Google Cloud IAM mechanism.
2. Enforce tenant, Google Cloud project, enterprise, device, and environment scope.
3. Discover and validate the provider MCP tool catalog and input schemas.
4. Expose only an explicit read-only capability allowlist.
5. Normalize and validate provider responses.
6. Minimize returned data using an explicit field allowlist.
7. Emit traceable audit and evidence records without secrets or unnecessary personal data.

No live provider call is authorized by this ADR alone.

## 3. Target architecture

```text
Application / Agent Runtime
          |
          v
IPL — System Intelligence & Governance
          |
          v
Stateful Orchestrator
          |
          v
Tool Governance Gateway
  - Principal / identity validation
  - Tenant and environment scope
  - Enterprise and device resource scope
  - Capability allowlist
  - Policy / risk decision
          |
          v
Android Enterprise Connector
  - OAuth / IAM credential provider
  - MCP client (Streamable HTTP)
  - Enterprise / device scope resolver
  - Management-mode resolver
  - Response validator
  - Data minimization
          |
          v
Google Android Device Management Remote MCP
          |
          +-- Enterprise metadata reads
          +-- Device metadata reads
          +-- Policy metadata reads
          |
          v
Validated, minimized read-only result

Evidence / audit / execution-state persistence
          |
          v
PostgreSQL or approved persistence adapter
```

The provider MCP endpoint is an external integration endpoint. It must not be treated as the user's local Android device MCP server or as a remote runtime-session creation API.

## 4. Scope

### 4.1 In scope

- Staging architecture and connector contract.
- Local development with a deterministic Mock Provider.
- Provider MCP discovery and schema validation.
- Read-only enterprise, device, and policy metadata retrieval, after eligibility and access gates are met.
- Work Profile and Fully Managed management-mode classification.
- Tenant and enterprise isolation.
- Response validation, data minimization, traceability, and audit evidence.
- Positive, negative, and failure-path automated tests.

### 4.2 Out of scope

The following are explicitly prohibited in Phase 1:

- Enterprise creation or modification.
- Enrollment-token creation, rotation, or deletion.
- Device enrollment, provisioning, or deprovisioning.
- Policy creation, update, patch, or deletion.
- Device lock, reboot, reset, or wipe.
- Device deletion.
- Application installation, removal, or configuration changes.
- Any other state-changing provider operation.
- Production credentials, production enterprise access, or production deployment.

Provider tool names and schemas must be discovered from the official MCP endpoint and validated against the approved allowlist. Names in this ADR are capability descriptions, not assumptions about exact wire-level tool names.

## 5. Management-mode requirements

### 5.1 Work Profile

The connector may report the provider-confirmed management mode and approved work-management metadata. It must not infer, retrieve, or expose personal-profile data. Work Profile scope must not be treated as device-wide authority.

### 5.2 Fully Managed

The connector may report provider-confirmed device-management metadata and policy/compliance information available to the authorized principal. Device-wide management mode does not grant this integration additional write permissions.

### 5.3 Unknown or unsupported mode

Missing, unknown, conflicting, or unsupported management-mode data must produce an explicit unverified/unsupported result. The system must not infer a mode from ownership labels, device model, user input, or enrollment assumptions. Any operation requiring a known mode must fail closed.

## 6. Read-only capability policy

The internal connector must maintain an explicit allowlist of provider MCP tools whose schemas and semantics have been reviewed as non-mutating.

Candidate capability categories:

| Capability | Intended use | Policy |
|---|---|---|
| Enterprise metadata read | Retrieve authorized enterprise metadata | Allow only after scope validation |
| Enterprise inventory read | List authorized enterprises where permitted | Allow only after scope validation |
| Device metadata read | Retrieve one authorized device | Allow only after scope validation |
| Device inventory read | List devices under an authorized enterprise | Allow only after scope validation |
| Policy metadata read | Retrieve one authorized policy | Allow only after scope validation |
| Policy inventory read | List authorized policies | Allow only after scope validation |

The exact provider tool names, input schemas, pagination behavior, and response fields must be verified from the live official MCP discovery contract before any live call is enabled. Unknown tools, unknown schema changes, or tools with ambiguous mutation semantics must be denied.

The allowlist must be enforced by the internal gateway, not merely by the Agent prompt or model instructions.

## 7. Security and governance requirements

### 7.1 Provider eligibility

Before enabling live Android Management API access, document and verify Google's current permissible-use eligibility for the actual project and intended deployment model. Verify applicable customer agreements, data-use disclosures, and other provider conditions.

A prototype, staging label, or successful OAuth authentication does not establish API-use eligibility. If eligibility is unverified, live provider integration remains blocked and development must use the Mock Provider.

### 7.2 Authentication and secrets

- Use the provider-supported OAuth 2.0 and Google Cloud IAM flow.
- Do not use API keys for the Remote MCP endpoint.
- Use a dedicated staging workload identity/service identity with least privilege.
- Keep credentials in an approved Secret Manager.
- Do not commit credentials, tokens, private keys, service-account key files, or secret values.
- Do not expose credentials to Agent context, MCP tool results, logs, traces, or evidence bundles.
- Prefer keyless workload identity where supported and approved.

### 7.3 Authorization

Before every provider operation, validate:

- Authenticated principal and credential provenance.
- Tenant identity.
- Staging environment identity.
- Google Cloud project scope.
- Enterprise resource scope.
- Device or policy resource scope.
- Exact provider MCP tool name and schema version.
- Read-only capability classification.
- Granted IAM permissions and applicable policy.

Unknown, missing, stale, or conflicting authorization context must result in DENY.

### 7.4 Data minimization and privacy

The connector must return only fields required for the approved staging use case. Candidate fields include resource identifiers, management mode, provider-reported state, applied policy reference, compliance state, and relevant timestamps, where available and justified.

Sensitive identifiers and personal information—including serial numbers, IMEI/MEID, MAC addresses, phone numbers, user identifiers, application inventories, and personal-profile data—must be excluded by default. Any proposed expansion requires a documented purpose, privacy review, and separate approval.

### 7.5 Fail-closed behavior

Deny or reject:

- Invalid or unverified identity.
- Missing tenant or environment context.
- Cross-tenant or cross-enterprise access.
- Unapproved Google Cloud project or enterprise.
- Unknown management mode when mode-specific interpretation is required.
- Unapproved MCP tools or schema drift.
- Unexpected response structures or prohibited fields.
- Any write-capable or ambiguous provider operation.
- Attempts to use staging authorization for production resources.

## 8. Execution lifecycle and evidence

```text
REQUEST_RECEIVED
  -> IDENTITY_VALIDATION
  -> TENANT_AND_ENVIRONMENT_SCOPE_VALIDATION
  -> IPL_POLICY_DECISION
  -> TOOL_GOVERNANCE_AUTHORIZATION
  -> PROVIDER_TOOL_ALLOWLIST_VALIDATION
  -> PROVIDER_MCP_READ
  -> RESPONSE_VALIDATION
  -> DATA_MINIMIZATION
  -> STATE / FRESHNESS RECONCILIATION
  -> EVIDENCE_PERSISTENCE
  -> COMPLETED | FAILED | UNKNOWN
```

A timeout or transport failure must not be interpreted as a successful read. The result must preserve the distinction between provider request success, provider-reported device state, and data freshness. Retries must respect provider pagination, quota, and request semantics.

Evidence should include the trace reference, principal/tenant scope references, environment, approved capability identifier, authorization decision, provider outcome, validation outcome, timestamp, and normalized result reference. Do not persist tokens or unnecessary sensitive device data.

## 9. Staging configuration gates

Live staging access is blocked until all applicable gates are independently verified:

1. Google API permissible-use eligibility and intended use case.
2. Dedicated staging Google Cloud project and ownership.
3. Android Management API enablement in that project.
4. Dedicated staging OAuth/workload identity.
5. Least-privilege IAM permissions and resource scope.
6. Secret Manager integration and secret-access audit.
7. Approved enterprise/device test scope.
8. Provider MCP discovery and exact read-only tool/schema verification.
9. Internal gateway allowlist and response filtering.
10. Audit/evidence and negative security tests.

No production project, credential, enterprise, or resource may be referenced by staging configuration.

## 10. Alternatives considered

### A. Build a custom provider-side MCP server

Rejected for Phase 1 because Google provides an official Remote MCP endpoint. A duplicate server would add protocol and provider-maintenance responsibilities without first establishing a capability gap.

### B. Call Android Management REST APIs directly

Deferred. Reconsider only if a documented provider MCP capability gap, protocol limitation, or operational requirement justifies direct REST integration. Any direct API path must pass the same IPL and Tool Governance Gateway controls.

### C. Official Google Remote MCP plus internal governed connector

Selected. This reuses the provider endpoint while retaining internal control over identity, tenant/resource scope, authorization, data minimization, response validation, and evidence.

## 11. Consequences and limitations

Positive:
- Reuses Google's official provider MCP endpoint.
- Avoids duplicating provider-side MCP implementation.
- Preserves a distinct internal governance boundary.
- Starts with read-only scope and supports staged capability expansion.
- Supports both Work Profile and Fully Managed classification where provider data is available.

Limitations:
- Google API eligibility and contractual conditions must be verified.
- Provider identity, IAM, and enterprise access must be configured independently.
- Device data availability depends on enrollment, policy, reporting, and provider behavior.
- Tool catalog and schemas may evolve and must be revalidated.
- Provider MCP availability does not replace internal authorization or audit controls.

## 12. Acceptance criteria

The staging read-only integration may be considered verified only when:

1. ADR receives formal architecture approval.
2. Google API permissible-use eligibility is documented.
3. Staging project and identity are independently verified.
4. OAuth and IAM permissions are tested and least-privilege reviewed.
5. Exact provider MCP tools and schemas are captured as evidence.
6. Only approved read-only tools are callable through the internal gateway.
7. Work Profile and Fully Managed are correctly distinguished from provider-confirmed data.
8. Unknown modes and schema drift fail closed.
9. Cross-tenant and cross-enterprise access attempts are denied.
10. Sensitive fields are filtered from normalized output and logs.
11. Provider errors, timeouts, pagination, and quota failures are handled safely.
12. Audit evidence is complete and contains no credentials.
13. Positive, negative, and regression tests pass.
14. Independent security review accepts the evidence.

## 13. Implementation plan

### Phase 0 — ADR and eligibility review
- Obtain architecture review and formal ADR approval.
- Verify Google API permissible-use eligibility and intended deployment model.
- Identify the staging project owner and approved enterprise test scope.
- Document OAuth/IAM and data-protection requirements.

**Exit:** Approved ADR and verified provider eligibility; otherwise live integration remains blocked.

### Phase 1 — Connector contract and Mock Provider
- Define the Android Enterprise Connector interface.
- Define normalized Enterprise, Device, Policy, and Compliance result schemas.
- Define tenant/project/enterprise/device scoping.
- Implement a deterministic Mock Provider.
- Define response field allowlists and error taxonomy.

**Exit:** Local tests pass without Google Cloud credentials or real device access.

### Phase 2 — Provider MCP client
- Implement Streamable HTTP MCP client.
- Implement approved OAuth/IAM credential acquisition.
- Discover provider tools and input schemas.
- Capture tool catalog/schema evidence.
- Enforce the reviewed read-only allowlist.

**Exit:** Provider contract and authentication are verified; no write-capable tool is exposed.

### Phase 3 — IPL and gateway integration
- Route every provider call through IPL decision-making and Tool Governance Gateway.
- Enforce principal, tenant, project, enterprise, device, and environment scope.
- Validate tool name, schema, and read-only classification.
- Integrate Orchestrator lifecycle and failure-state handling.

**Exit:** Authorization, isolation, and fail-closed tests pass.

### Phase 4 — Response and evidence controls
- Validate provider response structure and resource identity.
- Normalize management mode and status.
- Apply sensitive-field filtering.
- Persist audit metadata and evidence references.
- Validate trace continuity and secret redaction.

**Exit:** Evidence and privacy/security tests pass.

### Phase 5 — Staging verification
- Run automated Mock Provider tests.
- If and only if all live-access gates are approved, run limited staging read-only tests against explicitly authorized test resources.
- Test Work Profile and Fully Managed classifications.
- Test cross-tenant denial, unknown modes, schema drift, provider errors, and timeouts.
- Obtain independent security verification.

**Exit:** CI evidence and independent review accepted. This does not authorize production.

### Phase 6 — Future expansion
Any policy-write, enrollment, or device-command capability requires a separate ADR, risk assessment, explicit authorization, and independent security verification.

## 14. Decision and authorization boundary

**Decision status:** PROPOSED — pending formal review and approval.

This ADR and its implementation plan do not authorize:
- Production deployment or production API access.
- Live device enrollment or provisioning.
- Policy modification.
- Device lock, reboot, wipe, reset, or deletion.
- Any other state-changing device operation.

Staging live reads are also blocked until provider eligibility, project ownership, identity, IAM, enterprise scope, and internal governance gates are verified.

**Deployment authorization:** NOT GRANTED  
**Real device operations:** NOT AUTHORIZED  
**Production access:** NOT AUTHORIZED
