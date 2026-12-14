# Multi-Enterprise System-Wide Reference Architecture

**Document type:** System Architecture Reference  
**Version:** 0.1.0  
**Status:** Proposed — architecture review required  
**Related ADR:** [ADR-CLOUD-001](multi-enterprise-cloud-environment-adr.md)  
**Scope:** System-wide intelligence, governance, orchestration, integration, data, runtime and operations across AWS, Azure and self-hosted environments

## 1. Architecture objective

Define one system-wide logical architecture that can be instantiated for multiple enterprises and deployed on AWS, Microsoft Azure or self-hosted infrastructure while preserving common governance, authorization, state, evidence and operational contracts.

The architecture separates:
- system-wide intelligence/governance from execution lifecycle;
- components from functions and protocol interfaces;
- model inference authorization from tool/action authorization;
- enterprise control-plane metadata from tenant workload data;
- data, facts, evidence, knowledge, memory, context and state;
- application portability from provider-native infrastructure enforcement;
- CI verification from staging acceptance and production authorization.

A shared architecture is not equivalent to a shared data plane. The topology may be dedicated per enterprise, federated or selectively shared only when data classification and independent isolation tests permit it.

## 2. Canonical architecture invariants

1. **IPL is the system-wide intelligence and governance substrate.** It evaluates goals, context, policy, identity, risk, evidence, decisions and feedback. IPL is not an Agent or a node inside the execution loop.
2. **Stateful Orchestrator owns execution lifecycle and sequence.** It coordinates agents, context, tools, state transitions, retries and run outcomes. It does not replace IPL policy authority.
3. **Tool Governance Gateway is mandatory for external operations.** Every MCP, API, A2A-mediated tool, device or external-system operation passes pre-execution governance; response validation follows execution.
4. **Model Execution Authorization is a separate boundary.** Model/provider selection and inference requests require their own scoped authorization. Model authorization does not authorize tool execution or physical action.
5. **Authentication is not authorization.** Identity validity does not imply permission.
6. **HITL is an authority/autonomy layer for exceptions.** It handles escalated or high-risk decisions, not every routine task.
7. **Database is a persistence substrate.** It stores records, events, state, evidence references and versioned objects; it does not itself constitute Memory, Knowledge, Context or policy authority.
8. **Memory is not Conversation History, State or Knowledge Base.** Each has separate schema, scope, lifecycle and authorization.
9. **No implicit cross-tenant trust.** Tenant identity, data scope and execution context are immutable through a request and revalidated at every boundary.
10. **Fail closed on uncertainty.** Missing, invalid, expired, stale, mismatched or unverifiable identity, policy, evidence or artifact blocks governed execution.
11. **CI PASS is not deployment approval.** Staging acceptance, independent review, production change approval and runtime verification are separate gates.
12. **Provider neutrality does not remove provider-native security.** AWS, Azure and self-hosted profiles each demonstrate identity, network, secret, data, audit and recovery controls.

## 3. System-wide logical domains

These are logical responsibility boundaries, not OSI layers or a fixed physical deployment order.

| Domain | Responsibility | Core contracts |
|---|---|---|
| Enterprise Identity & Trust | User/workload identity, federation, device registration and trust scope | Issuer, subject, audience, tenant, environment, resource scope, validity |
| Ingress & API Boundary | Request authentication, schema limits, rate limits, correlation and tenant resolution | API contract, trace context, request envelope |
| IPL Intelligence & Governance | Goal/context/policy/risk/evidence evaluation and decision boundaries | Policy bundle, decision envelope, authorization evidence |
| Stateful Orchestration | Run lifecycle, state transitions, sequence, retries, scheduling and coordination | Run ID, state version, transition, idempotency |
| Agent Runtime | Executes an approved bounded agent task | Agent identity, task scope, capability, run state |
| Model Execution Boundary | Model/provider authorization, route constraints and inference contract | Provider/model/task, request digest, policy version, validity |
| Tool Governance Gateway | Pre-execution enforcement for MCP/API/device/external operation | Operation envelope, ALLOW/DENY/MODIFY/ESCALATE |
| MCP Integration | Capability discovery, session, invocation and response validation | MCP transport and capability contract |
| A2A Integration | Agent discovery, task assignment, status and result exchange | A2A task envelope, identity and delegation scope |
| Enterprise Integration | OSS/BSS, CRM, ITSM, databases, events and partner APIs | Connector contract, schema, rate limit and retry |
| Data & Evidence | Structured persistence, evidence objects, events and immutable artifacts | Tenant key, content digest, retention, provenance |
| Knowledge & Memory | Governed knowledge records and explicit memory objects | Version, source, scope, owner, retention, retrieval |
| Observability & Audit | Traces, metrics, logs, audit events, SLO and evidence quality | W3C trace context, redaction, integrity, retention |
| Human Authority / HITL | Exceptional approval, risk acceptance and escalation | Approver identity, role, decision, expiry, evidence |
| Quality & Evaluation | Contract tests, model/policy evaluation, runtime and release acceptance | Test report, evaluation record, acceptance state |

## 4. Logical reference diagram

~~~text
                  PLATFORM GOVERNANCE PLANE
       Architecture / Policy Catalog / Adapter Registry
        Artifact Provenance / Release / Fleet Posture
                            |
          Signed policy and versioned platform contracts
                            |
     +----------------------+-----------------------+
     |                      |                       |
     v                      v                       v
+------------+        +------------+          +-------------+
| Enterprise |        | Enterprise |          | Enterprise  |
| A Plane    |        | B Plane    |          | N Plane     |
+------------+        +------------+          +-------------+
     |                      |                       |
     v                      v                       v
 Identity & Trust      Identity & Trust        Identity & Trust
     |                      |                       |
     v                      v                       v
 Ingress / API         Ingress / API           Ingress / API
     |                      |                       |
     v                      v                       v
 IPL Governance <---- platform policy ----> Tenant IPL Context
     |
     v
 Stateful Orchestrator
     |
     +---------------------+----------------------+
     |                     |                      |
     v                     v                      v
 Agent Runtime       Model Execution        Tool Governance
                          Boundary              Gateway
                              |                    |
                              v                    v
                       Provider Adapters     MCP / A2A / API
                       AWS / Azure /         Device / OSS-BSS
                       Self-hosted           External Systems
                              |                    |
                              +----------+---------+
                                         |
                                         v
                       Response / Outcome Validator
                                         |
                                         v
                      Event / Evidence / State Update
                                         |
                   +---------------------+--------------------+
                   |                     |                    |
                   v                     v                    v
              PostgreSQL           Object Store          Event Stream
              Persistence          Artifacts             Optional
                   |                     |                    |
                   +---------------------+--------------------+
                                         |
                                         v
                          Observability / Audit / Evaluation
                                         |
                                         v
                          Feedback / Next Governed Loop
~~~

This is a logical architecture. Domains may run as separate services, processes or clusters. Physical colocation never removes the logical authorization boundary.

## 5. Multi-enterprise topology

### 5.1 Platform governance plane

The governance plane provides shared standards and versioned control artifacts:

- platform architecture versions and mandatory invariants;
- signed global policy bundles and approved policy schema;
- capability and provider-adapter contracts;
- approved runtime/image/model provenance records;
- deployment templates, baseline controls and conformance results;
- release ledger, acceptance metadata and non-sensitive fleet health.

It must not become an implicit data lake for enterprise payloads. Aggregated metrics and governance reports must be minimized, tenant-scoped and approved.

### 5.2 Enterprise workload plane

Every enterprise workload plane has:
- explicit enterprise identifier and tenant namespace;
- its own identity trust relationship and authorization scopes;
- IPL policy context and enterprise policy overlay;
- Orchestrator run-state namespace;
- model/provider authorization scope;
- Tool Governance Gateway and external capability allowlist;
- data, evidence and audit ownership;
- secret/key references and retention rules;
- operational owner and recovery contract.

Enterprise planes cannot read or execute against another enterprise's context, memory, knowledge, state, evidence or tools unless an explicit federation contract authorizes a narrowly scoped exchange.

### 5.3 Isolation tiers

| Tier | Compute | Data and keys | Network | Suitable use |
|---|---|---|---|---|
| T1 Logical | Shared runtime with tenant identity and quotas | Tenant-bound records and scoped keys; cross-tenant negative tests | Namespace/policy segmentation and default deny | Approved lower-risk workloads |
| T2 Dedicated workload | Dedicated cluster or strongly isolated workload | Dedicated DB/DB instance, object scope and key scope | Dedicated network segment | Strong enterprise separation |
| T3 Dedicated enterprise | Separate account/subscription/project and dedicated cluster, or isolated self-hosted estate | Dedicated persistence, backup, audit and customer key ownership | Dedicated network/admin boundary | High-sensitivity, regulated or customer-mandated isolation |

The enterprise chooses the tier from its data classification and threat model. A Kubernetes namespace alone is not proof of complete tenant isolation.

## 6. Execution request and decision contracts

### 6.1 Canonical request envelope

A governed request includes, as applicable:

- request, trace and validated W3C trace-context identifiers;
- enterprise, tenant, environment and workload identity reference;
- actor and delegation context;
- goal, task type and resource scope;
- input/data classification and source references;
- idempotency key and expected state version;
- policy bundle ID/version;
- allowed model/provider/task constraints or external capability ID;
- request payload digest and retention class;
- requested action class, reversibility and impact classification.

Tenant and identity fields are not trusted merely because the caller supplied them. They are resolved and validated against authenticated identity and platform registration.

### 6.2 IPL decision contract

IPL evaluates actor identity, enterprise, tenant and environment; task goal and business purpose; platform and enterprise policies; data classification, residency and retention; evidence quality and freshness; model/agent/tool capability; risk, impact and reversibility; quotas; and HITL requirements.

Decision result: **ALLOW, DENY, MODIFY or ESCALATE**.

MODIFY creates a new candidate envelope and must be reevaluated. ESCALATE pauses execution until an authorized person or service resolves the exact request. Missing fields are never defaulted into allow.

### 6.3 Model execution boundary

A model request is bound to enterprise/tenant, workload identity, provider/model/runtime, deployment region, task type, data classification, canonical request digest, policy version, expiry and permitted input/output schema.

The provider adapter executes only after authorization. It validates the response and records required evidence metadata. Routing must not silently widen region, tenant, model family or data scope.

### 6.4 Tool Governance Gateway

Every external tool operation includes actor/workload identity, enterprise/tenant, connector/capability, protocol/method, target resource, validated input schema/digest, effect classification, impact, reversibility, idempotency, policy and approval reference.

The Gateway checks identity, scope, input, risk, safety, impact, reversibility and approval before external execution. It validates the response after execution and records a redacted result. Direct outbound network access that bypasses the Gateway is prohibited for governed operations.

### 6.5 Stateful Orchestrator

The Orchestrator creates a run with initial state/version; sequences authorized agents, model calls and tools; enforces timeout/retry/idempotency; persists checkpoints and events; handles partial failure/cancellation/compensation; validates expected-version transitions; and closes runs with outcome, evidence and evaluation references.

IPL remains the decision authority. Orchestrator must not reinterpret DENY or treat policy-service unavailability as ALLOW.

## 7. Data and persistence architecture

| Data class | Content | Persistence guidance |
|---|---|---|
| Operational source data | Enterprise data, API responses, events | Source remains authoritative unless a governed replica is defined |
| Facts | Validated structured claims | Versioned record with source and validation references |
| Evidence | Reports, test results, content and binary artifacts | Immutable object storage where possible; digest and retention metadata |
| Knowledge | Curated, validated, versioned information | Governed repository with source, owner, review and expiry |
| Memory objects | Explicitly selected/retained context objects | Separate scope, creation, retrieval and lifecycle from transcript |
| Conversation history | Interaction records under privacy/retention rules | Dedicated access and retention contract; not interchangeable with memory |
| Agent/run state | Versioned execution state, checkpoints and transition events | Transactional state repository, conditional transitions and audit |
| Policy/configuration | Signed policy, adapter config and deployment manifests | Version-controlled, reviewed and integrity-verified |
| Observability | Metrics, traces and redacted logs | Tenant-aware telemetry store with retention/access policy |

PostgreSQL is the initial relational reference for structured state and records. Object storage holds larger evidence/artifact payloads. Event streaming is introduced where asynchronous delivery, replay, throughput or decoupling justify it.

Every tenant record is scoped by authenticated tenant context, not a caller-controlled query parameter alone. RLS is defense in depth; runtime roles must be non-superuser and must not bypass RLS. Negative tests cover missing and incorrect tenant context. Backups and exports inherit data classification, encryption, retention and residency rules.

Evidence metadata should include stable artifact/evidence ID, enterprise/tenant scope, content type, byte size, immutable storage reference, canonical SHA-256, verification status, trace reference, creation time and retention expiry. Where required, bind it to source commit, build run, artifact digest, verifier and timestamp.

## 8. Provider adapter architecture

Core services consume interfaces instead of importing provider SDKs throughout business logic.

| Adapter interface | Required operations | Security requirement |
|---|---|---|
| Workload Identity | Resolve subject, audience, tenant, scopes, expiry and exchange | Short-lived credentials and issuer/audience/subject validation |
| Secret Provider | Resolve secret reference/version and rotation metadata | No secret literals in source/logs; least privilege |
| Key Provider | Encrypt/decrypt or sign/verify | Key scope, separation, access audit and rotation |
| Artifact Registry | Resolve immutable image/artifact digest and signature | Provenance, signature and policy verification |
| Relational Persistence | Transaction, conditional state transition and tenant context | Tenant enforcement and least-privilege DB role |
| Object Storage | Immutable put/get, metadata, retention and integrity | Tenant-bound path/role and checksum verification |
| Event Transport | Publish/consume, idempotency, schema and delivery | Authenticated producer/consumer and bounded replay |
| Network/Ingress | Private routing, TLS, DNS, egress and service identity | Default deny and bypass tests |
| Telemetry Exporter | Export redacted traces, metrics and logs | Tenant scope and secret/payload redaction |
| Backup/Recovery | Snapshot, immutable copy, restore and verification | Separate backup access and tested recovery |

Each adapter publishes a capability manifest with supported operations, limitations, version, identity mechanism, data residency, availability behavior and conformance result.

## 9. Deployment profiles

### 9.1 AWS

**Control boundary:** AWS Organization → platform/security/infrastructure/workload OUs → separate accounts by environment, enterprise and criticality as justified.

Candidate services: IAM Identity Center and IAM roles; EKS Pod Identity or IRSA; EKS; Secrets Manager and KMS; ECR; VPC/private connectivity; RDS/Aurora PostgreSQL; S3; CloudTrail/CloudWatch and OpenTelemetry pipeline.

Required proof: account boundaries/guardrails, workload role/trust policy, secret access/rotation, VPC/egress, EKS policy/pod hardening, persistence/RLS, backup/restore and artifact-signature verification.

### 9.2 Azure

**Control boundary:** Microsoft Entra tenant → management groups → platform/workload landing zones → subscriptions/resource groups by environment and enterprise requirements.

Candidate services: Microsoft Entra ID and managed identities; AKS Workload ID; AKS; Key Vault/Managed HSM; ACR; VNet/NSG/private DNS/Private Link; Azure Database for PostgreSQL; Blob Storage; Azure Activity Log/Azure Monitor and OpenTelemetry pipeline.

Required proof: management-group/subscription boundaries, workload identity federation, key-vault scope/rotation, private network/egress, AKS pod security, persistence/RLS, backup/restore and artifact signatures.

### 9.3 Self-hosted

**Control boundary:** customer administrative domain → separate platform/tenant clusters or strong workload boundaries → dedicated data, key and network zones according to isolation tier.

Candidate capabilities: OIDC identity provider; highly available Kubernetes; customer-approved secret manager and KMS/HSM; private OCI registry; PostgreSQL; object storage; network policy/firewall/DNS/TLS; OpenTelemetry Collector; offline artifact mirror and signed configuration transfer where disconnected.

Required proof: named control-plane/SRE owner, cluster lifecycle/patching, restore test, identity/key ownership, egress restrictions, tenant isolation, audit retention, capacity/failure-domain test and independent acceptance.

## 10. Environment and release topology

- **DEV:** fast iteration using synthetic data.
- **TEST/INTEGRATION:** contract, security, tenant-isolation and failure tests.
- **STAGING:** production-like topology using non-production credentials and approved data.
- **PRODUCTION:** independently accepted and formally authorized customer-serving runtime.

Promote immutable artifacts, not rebuilt binaries. Each environment consumes its own identity and secret configuration. Policy bundles and application configuration are versioned and bound to the release record.

A deployment record includes target, authorized actor, artifact digest, configuration/policy versions, before/after runtime identity, rollout result, health evaluation, rollback state and verifier evidence.

## 11. Security model and threat boundaries

Threats include cross-enterprise exposure; confused deputy and token-scope substitution; Gateway bypass; unapproved model/region/data egress; secret/key compromise; compromised image/dependency/model/policy; CI runner or deployment-credential misuse; database RLS bypass; event replay/duplicate action; control-plane compromise; self-hosted drift; and audit evidence alteration.

Required controls:

- Threat model for each trust boundary and external integration.
- Least privilege and short-lived workload identity.
- Explicit policy and Gateway enforcement before external I/O.
- Network egress controls and negative bypass tests.
- Tenant context derived from authenticated identity and preserved end to end.
- Signed, digest-bound source/runtime/model/policy artifacts.
- Secret/key isolation and tested rotation/revocation.
- Non-root, restricted workload security, network policy and admission checks.
- RLS plus independent cross-tenant tests.
- Idempotency, replay protection and version-checked state transitions.
- Append-only/tamper-evident audit with verifier and timestamp.
- Backup/restore and disaster recovery exercises.
- Findings resolved or formally risk-accepted by authorized owners.

## 12. Observability and operations

Use OpenTelemetry trace propagation where supported. Correlate ingress, IPL decision, Orchestrator run, model authorization, tool authorization, external operation, response validation, persistence and evaluation.

Minimum operational dimensions: enterprise/tenant/environment as allowed; workload and deployment version; trace/run/state version; policy/version and decision category; model/provider/runtime identifier without prompt/secret payload; connector/capability and sanitized operation type; latency, queueing, timeout and retries; validation/outcome; evidence/audit reference.

Define SLI/SLOs for availability, request success, end-to-end latency, policy decision latency, queue age, errors, state consistency, Gateway denial correctness, telemetry delivery and recovery. Numerical targets belong to each service owner; do not invent generic thresholds.

## 13. Reliability and failure handling

| Failure | Required behavior |
|---|---|
| IPL unavailable or policy invalid | Stop governed execution; use only an explicitly approved, valid local policy envelope where permitted |
| Identity provider unavailable | No new credential escalation; continue only within a previously validated validity contract |
| Gateway unavailable | No external tool/API/device execution |
| Model provider unavailable | Use only an explicitly pre-authorized alternate route; otherwise return degraded/denied result |
| Database unavailable | Stop stateful execution when state/evidence durability is required |
| Object store unavailable | Do not claim evidence/artifact persistence |
| Event broker unavailable | Apply bounded retry/outbox and preserve idempotency/state |
| Telemetry backend unavailable | Preserve mandatory audit; optional telemetry may buffer within declared bounds |
| Policy/model expired or unverified | Reject activation/execution |
| Tenant mismatch | DENY and emit a security audit event without exposing foreign data |
| Deployment health gate fails | Stop rollout and invoke approved rollback/traffic-shift procedure |

HITL resolves only a valid escalation request within its authority. It cannot override legal constraints or independent deterministic safety interlocks.

## 14. Architecture fitness and conformance tests

Every provider profile runs the common contract suite plus provider-specific tests.

| Test family | Required scenarios | Evidence |
|---|---|---|
| Identity | Issuer, subject, audience, tenant, environment, expiry, revocation and scope | Identity verification report |
| Tenant isolation | Cross-tenant reads/writes, object/cache/policy/tool scope | Negative-test report and audit references |
| IPL policy | ALLOW, DENY, MODIFY revalidation, ESCALATE, missing policy/outage | Policy conformance result |
| Model execution | Provider/model/task allowlist, request-digest binding, region and response validation | Model-boundary report |
| Tool Gateway | MCP/API/device authorization, deny-no-network, bypass and response validation | Gateway negative-test report |
| Persistence | RLS, role capabilities, transaction, version conflict and outbox/replay | DB integration and state report |
| Evidence | Digest, signature, source binding, retention and expiry | Evidence verification report |
| Supply chain | Dependency lock, image SBOM, signature, provenance and vulnerability policy | Build attestation and scan |
| Network | Default deny, private path, egress allowlist, DNS/TLS and bypass | Network/security report |
| Secrets/keys | Access scope, retrieval, rotation, revocation, backup and restore | Secret/key control report |
| Operations | Health/readiness, load, limits, alerting, incident and rollback | Operations acceptance report |
| Recovery | DB/object restore, event replay, RTO/RPO and failover | Recovery exercise report |

A provider adapter is CONFORMANT only when applicable common and provider-specific tests pass for the exact adapter version/environment. Missing evidence is NOT_VERIFIED, not PASS.

## 15. System evolution and compatibility

- Maintain versioned contracts for identity, policy, run state, tool operations, model authorization, events and evidence.
- Use backward-compatible schema evolution where possible; use explicit migration ADRs for breaking changes.
- Keep provider SDKs inside adapter packages.
- Keep system-wide invariants in policy and contract tests, not provider-specific application branches.
- Track provider service deprecations, Kubernetes/runtime support, database versions, model/provider changes and security advisories.
- Re-run adapter conformance after API, SDK, runtime or configuration changes.
- Maintain data/evidence export and migration paths; record lock-in risk for proprietary queues, databases, model features and security APIs.
- Do not equate API compatibility with operational or security equivalence.

## 16. Current readiness

**Existing repository reference capabilities:** IPL-governed model routing; FastAPI Orchestrator entrypoint; metadata-only telemetry collector with SQLite persistence; PostgreSQL claim-check RLS migration; Docker Compose local runtime and CI smoke tests.

**Not established by this document:** production provider adapters; complete enterprise tenant plane; cloud identity integrations; secret-manager integrations; cloud infrastructure-as-code; production deployment pipeline; live cloud runtime.

**Architecture-ready:** ownership, tenancy, data classification, identity, provider, network, persistence, SLO/RTO/RPO, evidence and acceptance decisions are recorded and independently reviewed.

**Staging-ready:** target landing zone, workload identity, secrets, network, persistence, registry and deployment path are configured and verified by non-production evidence.

**Production-ready:** staging acceptance plus independent security review, required controls, operational ownership, recovery exercise, change approval and exact-release authorization.

## 17. Related documentation

- [Cloud Environment ADR](multi-enterprise-cloud-environment-adr.md)
- [Architecture Documentation Index](README.md)
- [Five-Boundary Runtime Validation Contract](five-boundary-runtime-validation-contract.md)
- [GitHub App Authentication & Governed API Execution](github-app-authentication-governed-api-execution.md)
- [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md)
- [Production Readiness Evidence Plan](../operations/github-app-production-readiness-evidence.md)

---

*Proposed reference architecture only. No cloud provider, tenant, identity, infrastructure, repository setting or deployment is configured by this document.*
