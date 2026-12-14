# Phase 0 — Enterprise Requirements Inventory

**Document type:** Enterprise architecture intake and requirements baseline  
**Version:** 0.1.0  
**Status:** Proposed — incomplete; enterprise-owner validation required  
**Scope:** Multi-enterprise platform and AWS, Azure and self-hosted deployment profiles  
**Related ADR:** ADR-CLOUD-001  
**Approval state:** NOT APPROVED — no accountable enterprise/customer owners or complete requirement records have been supplied

## 1. Purpose and operating rule

This inventory is the source of record for requirements that determine the deployment boundary, data controls, identity model, availability design and operating responsibility for each enterprise and workload.

Do not infer legal entity, customer, location, data residency, criticality, regulatory applicability, recovery target, isolation tier or production approval from the existence of source code or a passing CI run.

Use the following value states consistently:

- CONFIRMED — supported by an authoritative record and verifier.
- PROPOSED — suggested baseline awaiting owner approval.
- UNKNOWN — not supplied or not yet discovered.
- NOT_VERIFIED — an assertion exists but sufficient evidence is unavailable.
- NOT_APPLICABLE — explicitly assessed and approved as irrelevant, with rationale.
- BLOCKED — a prerequisite prevents the decision or activity.

Blank values are not treated as approval or as a safe default.

## 2. Current repository-backed baseline

| Item | Observed baseline | Status / interpretation |
|---|---|---|
| GitHub repository | sixthu98-dev/agentic_ai_automated_workflows | CONFIRMED |
| Repository visibility | Public | CONFIRMED; committed contents are publicly readable |
| Default branch | main | CONFIRMED |
| Main branch protection | protected=false at last API check | CONFIRMED at the checked timestamp; no active ruleset returned |
| Active/inherited repository rulesets | Empty list at last API check | CONFIRMED at the checked timestamp |
| Existing local runtime reference | Docker Compose with Orchestrator and telemetry collector | Source/configuration exists; not proof of shared or production deployment |
| Model routing reference | IPL-governed model router | Source-level reference only |
| Telemetry collector | Metadata-only FastAPI service with SQLite persistence | Source-level reference only |
| Claim-check persistence | PostgreSQL RLS migration and CI FORCE RLS integration test | CI verification only; no production database deployment established |
| Provider deployment | No AWS, Azure or self-hosted target identified | UNKNOWN / NOT ESTABLISHED |
| Workload identity / secret manager / KMS | No live target configuration evidenced | NOT ESTABLISHED |
| Production staging environments | No target environment or deployment evidence supplied | NOT ESTABLISHED |
| Enterprise/customer inventory | No named legal entities, customer tenants or accountable owners recorded in this intake | UNKNOWN |

The repository's public visibility is not a statement about the sensitivity of future enterprise runtime data. It is a boundary on what may be committed here: secret values, private keys, customer payloads, restricted evidence and sensitive environment configuration must not be placed in this public repository.

## 3. Enterprise registry

No enterprise/customer record is currently confirmed by this intake. Create one row per legal enterprise and separate workload/environment records beneath it. Do not create synthetic customer identities.

| Field | Required value | Current status |
|---|---|---|
| Enterprise ID | Stable non-secret identifier | UNKNOWN |
| Legal entity / customer name | Approved legal/business name | UNKNOWN |
| Enterprise owner | Named accountable business owner and role | UNKNOWN |
| Technical owner | Named platform/application owner and role | UNKNOWN |
| Security owner | Named security decision owner | UNKNOWN |
| Data owner | Named data classification/residency owner | UNKNOWN |
| Operations owner | Named SRE / service operations owner | UNKNOWN |
| Contract / service scope | Approved service, geography and contractual boundary | UNKNOWN |
| Workload(s) | Inventory of services, tasks, integrations and data flows | UNKNOWN |
| Target provider profile | AWS / Azure / Self-hosted / hybrid | UNKNOWN |
| Target environment(s) | DEV / TEST / STAGING / PRODUCTION | UNKNOWN |
| Residency / allowed locations | Approved country, region, site and transfer restrictions | UNKNOWN |
| Isolation tier | T1 / T2 / T3 with threat-model rationale | UNKNOWN |
| Data classes | Approved classification labels per data object | UNKNOWN |
| Identity / federation | Issuer, subject model, audience, tenant and lifecycle | UNKNOWN |
| Network boundary | Ingress, egress, private connectivity, DNS and trust zones | UNKNOWN |
| Availability / recovery | Approved SLO, RTO, RPO and service hours | UNKNOWN |
| Retention / deletion | Data and evidence retention, deletion and export requirements | UNKNOWN |
| Regulatory / contractual controls | Applicability confirmed by the responsible legal/compliance owner | UNKNOWN |
| Acceptance authorities | Required independent reviewers and sign-off roles | UNKNOWN |

## 4. Candidate workload inventory derived from the current repository

These entries describe source-level components to be assessed. They do not assert that the components are deployed, customer-facing or production-ready.

| Workload ID | Reference workload | Observed function | Candidate data types | Deployment state |
|---|---|---|---|---|
| WL-IPL-001 | IPL model routing | Policy-governed provider/model route reference | Task metadata, model identifiers, policy decision metadata and request content at runtime | Source exists; production deployment NOT ESTABLISHED |
| WL-ORCH-001 | FastAPI Orchestrator | Authenticated model request entrypoint and execution coordination reference | Request payload, execution outcome, identity reference and state | Source exists; production deployment NOT ESTABLISHED |
| WL-TEL-001 | Telemetry collector | Metadata-only telemetry ingestion and SQLite persistence | Provider/model/task metadata, elapsed time, outcome and constrained error class | Source exists; local/test reference only |
| WL-EVD-001 | Claim-check persistence | Artifact metadata, content digest, tenant binding, retention and PostgreSQL RLS | Evidence references and artifact metadata; external artifact payload may carry its source classification | Migration and CI test exist; production deployment NOT ESTABLISHED |
| WL-GOV-001 | Tool Governance Gateway / external integrations | Planned governed boundary for MCP/API/device/external operations | Operation envelope, input digest, authorization decision and sanitized result | Architecture contract; target runtime NOT ESTABLISHED |

Add a separate workload row for each provider adapter, MCP server, A2A agent, OSS/BSS connector, external API, knowledge service, memory service, database, event stream and operational subsystem when its scope is known.

## 5. Workload requirement template

For each workload, record:

| Requirement group | Required questions / evidence |
|---|---|
| Purpose and criticality | Business outcome, users, owner, service criticality, dependencies and impact of failure |
| Data flow | Sources, sinks, transformations, data subjects, data classes, evidence and retention |
| Identity | Human and workload principals, issuer, subject, audience, delegation, scopes, rotation and revocation |
| Authorization | IPL policy, Orchestrator sequence, Model Execution Authorization and Tool Governance Gateway scope |
| Tenant boundary | Tenant-resolution source, cache isolation, DB context, object scope, key scope and cross-tenant denial tests |
| Placement | Provider, region/site, environment, compute class, GPU/NPU requirement and offline mode |
| Network | Ingress, egress, service-to-service paths, DNS, TLS, firewall and private endpoint requirements |
| Persistence | Transactional state, event log, object artifacts, evidence references, memory and knowledge lifecycle |
| Security | Threat model, secure configuration, supply chain, vulnerability response, audit and incident process |
| Reliability | Availability target, scaling, capacity, latency budget, dependency outage behavior and failover |
| Recovery | RTO, RPO, backup owner, immutable copy, restore test and rollback |
| Governance | Data owner, security owner, architecture owner, independent reviewer, approval and risk acceptance |
| Cost / support | Capacity estimate, cost owner, support window, escalation and component lifecycle |

## 6. Environment requirements

| Environment | Required boundary | Minimum data rule | Approval / evidence |
|---|---|---|---|
| DEV | Developer-scoped identity and isolated resources | Synthetic data by default; no production secrets | Source review and local/CI verification |
| TEST / INTEGRATION | Isolated test identities, test data, temporary resources and controlled connectivity | Synthetic fixtures; masked data only with owner approval | Contract, negative, security and integration tests |
| STAGING | Production-like topology with independent staging identities and secrets | Non-production data approved for the environment | Immutable artifact, config, security E2E, operational and recovery evidence |
| PRODUCTION | Explicit enterprise administrative, network, identity, data and operations boundary | Approved production data only | Independent acceptance, change approval, release binding and post-deploy verification |

No environment is inferred from a Git branch name. Production credentials must not be shared with non-production.

## 7. Requirement completion and approval gates

| Gate | Required evidence | Current state |
|---|---|---|
| G0 — Enterprise identity | Legal entity, service boundary and accountable owner | BLOCKED |
| G1 — Workload scope | Workload inventory, criticality and dependencies | BLOCKED |
| G2 — Data governance | Classification, data-flow map, residency and retention approval | BLOCKED |
| G3 — Tenant isolation | Per-workload T1/T2/T3 decision and negative-test plan | BLOCKED |
| G4 — Identity and network | Identity trust, scopes, egress and network boundary | BLOCKED |
| G5 — Reliability and operations | SLO, RTO/RPO, support, backup and recovery ownership | BLOCKED |
| G6 — Provider selection | Provider/region/site and provider-specific foundation ADR | BLOCKED |
| G7 — Independent approval | Architecture, security, data, enterprise and platform owner decisions | BLOCKED |

## 8. Decision record

**Phase 0 inventory status:** PREPARED FOR REVIEW — NOT COMPLETE / NOT APPROVED.  
**Confirmed enterprise/customer records:** None supplied in this intake.  
**Confirmed production workload records:** None.  
**Provider selected:** None.  
**Isolation tier assigned to a real enterprise:** None.  
**Infrastructure provisioning authorized by this inventory:** No.

Phase 0 exits only when all in-scope enterprise and workload records have an accountable owner, required fields are either confirmed or explicitly accepted as not applicable, and the architecture, security and data owners approve the inventory and associated data-flow/classification decisions.

---

*This document is an intake template and evidence-backed repository baseline. It does not create a customer, infer legal obligations, configure infrastructure or authorize deployment.*
