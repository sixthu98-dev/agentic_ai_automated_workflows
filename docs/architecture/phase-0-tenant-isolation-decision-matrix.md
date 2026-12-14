# Phase 0 — Tenant Isolation Decision Matrix

**Document type:** Tenant isolation decision record and acceptance matrix  
**Version:** 0.1.0  
**Status:** Proposed — enterprise threat model and owner approval required  
**Scope:** Multi-enterprise workloads and AWS, Azure and self-hosted deployment profiles  
**Decision authority:** Enterprise Service Owner, Security Owner, Data Owner and Platform Architecture Owner  
**Approval state:** No real enterprise/workload tier assigned; all assignments remain UNKNOWN

## 1. Purpose

Determine the minimum isolation boundary for each enterprise and workload based on data classification, business criticality, threat model, legal/contractual requirements, blast radius, operational capability and recovery needs.

Tenant isolation is a property of the whole execution path. A database RLS policy, Kubernetes namespace, API gateway, encryption key or cloud account alone does not establish complete isolation.

## 2. Isolation dimensions

Every workload assessment must cover all of the following:

1. Administrative boundary — who can administer the platform, cluster, tenant and data.
2. Identity boundary — tenant-bound human and workload identities, issuers, audiences, scopes and revocation.
3. Compute boundary — shared process, namespace, node pool, dedicated cluster or dedicated infrastructure.
4. Network boundary — ingress/egress, service-to-service trust, DNS, private paths and control-plane access.
5. Data boundary — DB roles, schemas/instances, RLS, object storage, event topics, caches, replicas and backups.
6. Cryptographic boundary — key ownership, key scope, encryption, rotation and revocation.
7. Policy boundary — platform invariants, enterprise policy, workload/resource authorization and evidence.
8. Observability boundary — tenant-scoped logs, traces, metrics, audit, alerting and support access.
9. Recovery boundary — backups, restore permissions, RPO/RTO, deletion and incident blast radius.
10. Supply-chain boundary — image, dependency, model, policy and configuration provenance.

## 3. Isolation tiers

| Tier | Name | Minimum reference boundary | Suitable profile | Required condition |
|---|---|---|---|---|
| T1 | Logical isolation | Shared platform/runtime is permitted only with tenant context derived from trusted identity; per-tenant authorization, quotas, DB RLS where applicable, object/event/cache scoping, audit partitioning and tested network/policy boundaries | Lower sensitivity; explicitly approved shared service | Cross-tenant negative tests pass; threat model accepts shared control-plane and runtime blast radius |
| T2 | Dedicated workload | Dedicated workload namespace and service identities plus dedicated DB/DB instance or isolated data boundary, tenant-scoped keys, network segment/policies, separate workload secrets and recovery controls; node/cluster separation where threat model requires | Confidential data or stronger operational separation | Shared control-plane/admin risk is documented and accepted; isolation tests cover all data and runtime paths |
| T3 | Dedicated enterprise | Dedicated cloud account/subscription/project or equivalent self-hosted administrative domain; dedicated cluster/runtime, network, data stores, keys, backups, audit and deployment authority | Restricted/high-criticality/regulated/customer-mandated workloads | Enterprise retains explicit administrative/key/data ownership; separate operations and recovery evidence passes |

A namespace by itself is not T2. A cloud account by itself is not proof of a secure T3. Each tier still requires identity, network, data, key, audit and operational controls.

## 4. Classification-to-tier default mapping

This mapping is a conservative platform recommendation, not a legal classification decision.

| Data class | Default minimum tier | Conditions / exceptions |
|---|---|---|
| C0 Public | T1 may be sufficient | Integrity, abuse prevention and service isolation still required |
| C1 Internal | T1 may be accepted | Requires tenant-aware identity, authorization, persistence, network and negative tests |
| C2 Confidential | T2 default | T1 only with documented threat model, independent cross-tenant tests and explicit risk acceptance by security/data owners |
| C3 Restricted | T3 default | Any lower tier requires a documented legal/contractual analysis and explicit senior security/data-owner risk acceptance; prohibited where law/contract requires stronger separation |

If a workload processes mixed data classes, use the highest applicable classification for that workload path. A separate workload or data minimization step may be used to isolate lower-class records, but must be documented and tested.

## 5. Workload decision matrix

| Workload / data path | Provisional data class | Default isolation recommendation | Current assignment |
|---|---|---|---|
| Public website/static public docs | C0 | T1 | NOT APPLICABLE until a real workload is registered |
| Internal service metadata and sanitized metrics | C1 | T1 | UNKNOWN |
| IPL execution context, policy decisions and Orchestrator run state | C1/C2 depending on tenant/request identifiers and payload | T1 or T2 by actual content | UNKNOWN |
| Model requests, prompts, completions and retrieval context | C2 baseline; may be C3 | T2 default; T3 for C3 | UNKNOWN |
| Enterprise OSS/BSS/CRM/ITSM and customer data | C2 baseline; may be C3 by field/legal class | T2 default; T3 for C3 | UNKNOWN |
| Knowledge records derived from enterprise sources | Inherit highest source class | Same or stronger tier as source | UNKNOWN |
| Memory objects and conversation history | Inherit source/context class | Same or stronger tier as source; separate retrieval lifecycle | UNKNOWN |
| Evidence/artifact payloads and claim-check blobs | Inherit payload source class | Same or stronger tier as source | UNKNOWN |
| Audit/security evidence | C2 baseline; C3 for sensitive security details | T2/T3 based on content | UNKNOWN |
| Secret/key material | C3 | Dedicated secret/key scope and restricted administration; target-specific T3 controls as required | Not to be stored in application DB or Git |
| Build/image artifacts and IaC state | C1/C2; C3 if secret material is embedded | Separate registry/state access and production boundary | UNKNOWN |

## 6. Required tenant-isolation controls

### 6.1 Identity and context

- Resolve tenant and enterprise scope from a trusted, validated identity or registration record.
- Do not trust tenant_id supplied only in a request body, URL or mutable header.
- Bind issuer, subject, audience, tenant, environment, workload, resource scope and token validity.
- Prevent cross-tenant credential, token, cache and session reuse.
- Use short-lived workload credentials and explicit rotation/revocation.
- Revalidate delegation and capability scope at each service boundary.

### 6.2 IPL and Orchestrator

- IPL evaluates platform invariants and enterprise policy within an immutable enterprise/tenant context.
- Enterprise policy may narrow but never weaken platform invariants.
- Orchestrator run IDs, checkpoints, retries, event keys and state transitions are tenant-scoped.
- Every transition validates expected state version and actor authority.
- Policy denial or governance outage must not be treated as allow.
- The platform governance plane receives only approved non-sensitive posture metadata, not implicit access to enterprise payloads.

### 6.3 Model execution

- Model authorization binds tenant, workload identity, provider/model, task type, data class, region, request digest, policy version and validity.
- Provider route and data egress are allowlisted by enterprise policy.
- No silent fallback to another provider, model, region or tenant scope.
- Provider-side telemetry and logs do not contain prompts/completions unless explicitly approved by the Data Owner.

### 6.4 Tool Governance Gateway and integrations

- Every MCP/API/A2A-mediated tool/device/external operation passes IPL decision and Tool Governance Gateway pre-execution enforcement.
- Authorize exact connector, method, operation, target resource, tenant and input digest.
- Validate result and operation outcome after execution.
- Network egress restrictions must make Gateway bypass testable and blocked.
- Do not replay a physical/financial/irreversible operation solely because an acknowledgement was lost; reconcile outcome and idempotency first.

### 6.5 Persistence and cache

- PostgreSQL runtime role is non-superuser and does not have BYPASSRLS.
- RLS policy is forced where applicable; tenant context is set transaction-locally from trusted identity.
- Missing tenant context returns no rows and rejects writes.
- Test SELECT, INSERT, UPDATE, DELETE, joins, functions, exports and background jobs for cross-tenant leakage.
- Object keys, signed URLs, event topics/consumer groups, caches, indexes, replicas and search retrieval are tenant-bound.
- Avoid shared cache keys without tenant and authorization scope in the key.
- Backups and restore/export tooling preserve tenant boundaries and data classification.

### 6.6 Keys, evidence and audit

- Separate tenant and environment key scopes; use external KMS/HSM/secret manager.
- Keep private keys, tokens and passwords out of source, ordinary database records, logs and artifacts.
- Bind evidence to enterprise, tenant, source commit, run, artifact digest, verifier, timestamp and retention.
- Audit access and policy decisions with redacted data; separate audit administration from workload administration.
- Memory, Knowledge, Evidence, Context, State and Conversation History have separate retrieval/retention/access contracts even when some metadata is stored in the same persistence system.

## 7. Provider mapping for each tier

| Tier | AWS | Azure | Self-hosted |
|---|---|---|---|
| T1 | Shared approved account/cluster with tenant IAM roles, namespaces, scoped services, RLS and network policy | Shared approved subscription/cluster with Entra/Workload ID, namespaces, scoped services, RLS and network policy | Shared cluster with OIDC identities, namespaces, NetworkPolicy, scoped stores/keys and independently tested tenant boundaries |
| T2 | Dedicated workload account or dedicated cluster/network/data/key boundary as threat model requires | Dedicated subscription or dedicated workload cluster/network/data/key boundary as required | Dedicated cluster or strongly isolated workload estate, dedicated DB/key/network and separate operations |
| T3 | Dedicated AWS account boundary, cluster, data, key, backup, audit and deployment authority | Dedicated subscription boundary, cluster, data, key, backup, audit and deployment authority | Dedicated customer administrative domain, cluster, storage, network, key/HSM, backups and operations |

Provider-native controls are not interchangeable. Run the same common conformance suite plus provider-specific identity, network, KMS, storage and recovery tests.

## 8. Required negative and conformance tests

| Test ID | Scenario | Required result |
|---|---|---|
| ISO-01 | Tenant A reads Tenant B record by direct ID | DENY / no data returned |
| ISO-02 | Missing or malformed tenant context | DENY; no query or operation executes |
| ISO-03 | Tenant A writes a record with Tenant B identifier | DENY |
| ISO-04 | Tenant A reuses Tenant B object reference or signed URL | DENY |
| ISO-05 | Cache key omits tenant/scope or collides across tenants | Test must fail; no cross-tenant value returned |
| ISO-06 | Wrong issuer, subject, audience, environment or expired workload identity | DENY before downstream access |
| ISO-07 | Tenant policy attempts to weaken a platform invariant | DENY / policy conflict |
| ISO-08 | Tool operation targets a resource outside tenant scope | Gateway DENY and zero outbound request |
| ISO-09 | Model route attempts an unapproved provider/region/model | Model authorization DENY and zero provider call |
| ISO-10 | Background job or export runs without tenant-scoped identity | DENY |
| ISO-11 | Backup/restore operator accesses another tenant beyond approved duty | DENY and audit |
| ISO-12 | Tenant offboarding and deletion request | Verify primary data, derivatives, cache, event, object, backup and retained audit handling under approved policy |

A test that only mocks policy output is insufficient for network/Gateway isolation. Where practical, observe the database, object store, broker, provider or external-operation boundary to prove no unauthorized access occurred.

## 9. Isolation decision procedure

For each enterprise/workload:

1. Confirm enterprise identity, owner and service boundary.
2. Complete field-level data classification and source-to-sink data-flow map.
3. Identify applicable residency, legal, contractual and customer requirements.
4. Determine criticality, blast radius, offline operation and recovery needs.
5. Select the minimum tier using Section 4, then raise it where threat model or contract requires.
6. Document shared control-plane/admin risks and provider-specific implementation.
7. Define conformance and negative tests before implementation.
8. Obtain Data Owner, Security Owner, Enterprise Service Owner and Platform Architecture approval.
9. Record the selected tier and rationale against a versioned enterprise/workload record.
10. Reassess on new data class, integration, provider, residency, threat or contract change.

## 10. Current decision and approval record

No enterprise/customer workload has been supplied with an accountable owner and field-level data inventory. Therefore, no real tenant is assigned T1, T2 or T3 by this document.

| Decision field | Current state |
|---|---|
| Enterprise / tenant | UNKNOWN |
| Workload | UNKNOWN |
| Data classification | PROVISIONAL ONLY |
| Recommended tier | NOT ASSIGNED |
| Threat model | NOT PROVIDED |
| Data Owner approval | PENDING |
| Security Owner approval | PENDING |
| Enterprise Service Owner approval | PENDING |
| Platform Architecture approval | PENDING |
| Independent review | PENDING |

**Phase 0 outcome:** decision matrix prepared; real tenant-tier decisions remain BLOCKED pending enterprise inventory, classification and owner approvals.

---

*This matrix is a decision framework, not evidence that any tenant is already isolated. No namespace, account, cluster, database, key, network or deployment has been created by this document.*
