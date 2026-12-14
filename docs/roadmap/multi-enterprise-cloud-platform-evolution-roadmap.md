# Multi-Enterprise Cloud Platform Evolution Roadmap

**Document type:** Architecture and platform evolution roadmap  
**Version:** 0.1.0  
**Status:** Proposed — sequencing baseline for review  
**Related ADR:** [ADR-CLOUD-001](../architecture/multi-enterprise-cloud-environment-adr.md)  
**Related architecture:** [Multi-Enterprise System-Wide Reference Architecture](../architecture/multi-enterprise-system-wide-reference-architecture.md)  
**Scope:** AWS, Azure and self-hosted platform evolution  
**Execution status:** Planning only; no infrastructure changes or deployments authorized

## 1. Purpose

Translate the multi-enterprise cloud architecture into controlled implementation stages. The roadmap prevents premature provider provisioning and production deployment before enterprise requirements, identity, tenancy, security, operating ownership and evidence requirements are approved.

The roadmap evolves one provider-neutral system core with three provider profiles. Profiles need not be deployed simultaneously. Each advances only when its prerequisites and acceptance gates are satisfied.

## 2. Evolution principles

1. Architecture and policy contracts precede provider resources.
2. Enterprise identity and tenant boundaries precede data-plane onboarding.
3. Provider adapters remain replaceable and expose capability manifests.
4. CI builds once and promotes immutable artifacts.
5. Infrastructure changes are reviewed as code and applied only through authorized deployment identities.
6. Staging acceptance is distinct from production readiness.
7. Independent reviewers validate exact commit, artifact digest, configuration version and target.
8. Production remains blocked when evidence, ownership, policy or authorization is missing.
9. No cross-enterprise data sharing is enabled by default.
10. Every phase produces durable evidence and an explicit gate decision.

## 3. Phase roadmap

### Phase 0 — Architecture and enterprise requirement baseline

**Working status:** Prepared for owner review; NOT COMPLETE / NOT APPROVED. Companion artifacts: [Enterprise Requirements Inventory](../architecture/phase-0-enterprise-requirements-inventory.md), [Data Classification Standard](../architecture/phase-0-data-classification-standard.md), and [Tenant Isolation Decision Matrix](../architecture/phase-0-tenant-isolation-decision-matrix.md). The current repository is public; no enterprise/customer records or accountable owner approvals are registered in this intake.

**Objective:** Complete enterprise and workload inventory before provider-specific build-out.

**Work items:**
- Establish enterprise/customer inventory, service owners and target deployment profiles.
- Classify data, model inputs/outputs, evidence, audit, memory and run-state records.
- Choose isolation tier T1, T2 or T3 per enterprise/workload.
- Record residency, allowed locations, retention, deletion and export constraints.
- Define service SLO, RTO, RPO, service hours and offline/disconnected requirements.
- Identify identity issuer, federation model, workload subjects and privileged-access ownership.
- Assign platform, enterprise, security, data, network and SRE accountable roles.
- Create threat model and architecture risk register.

**Deliverables:** Enterprise/workload inventory; data classification and data-flow map; isolation-tier decision matrix; identity trust/responsibility matrix; workload SLO/RTO/RPO register; architecture decision log and risk register.

**Exit gate:** Architecture, security, enterprise service and data owners approve the requirements baseline. Missing requirements remain NOT_VERIFIED; no provider provisioning begins.

### Phase 1 — Provider foundation and landing-zone design

**Objective:** Design AWS, Azure and self-hosted foundations to the same control contract.

**AWS workstream:**
- Design AWS Organizations structure and account boundaries.
- Define platform/security/infrastructure/workload account responsibilities.
- Specify IAM Identity Center and workload roles.
- Select EKS identity approach (Pod Identity or IRSA) after compatibility review.
- Specify VPC segmentation, egress, private endpoints, DNS and audit.
- Define Secrets Manager/KMS ownership and rotation.

**Azure workstream:**
- Design management-group and subscription boundaries using Azure Landing Zones.
- Specify Microsoft Entra human and workload identity.
- Specify AKS Workload ID requirements.
- Define VNet segmentation, private endpoints, DNS, ingress and egress.
- Define Key Vault/Managed HSM scope, rotation and recovery.
- Define activity/security logging and ownership.

**Self-hosted workstream:**
- Inventory hardware, virtualization, network, facilities and failure domains.
- Define cluster control-plane HA, worker capacity, storage and upgrade ownership.
- Specify OIDC federation and workload identity.
- Specify secret manager and KMS/HSM integration.
- Define private registry, image transfer, network policy and offline update lifecycle.
- Define patching, monitoring, backup and incident-response responsibility.

**Common deliverables:** Provider-specific foundation ADRs; network/trust-boundary diagrams; workload identity specifications; key/secret lifecycle policies; infrastructure-as-code module design/review plan; cost/capacity estimates based on real workload inventory.

**Exit gate:** Provider-specific ADRs and security designs are approved. No production resources are created by this documentation phase.

### Phase 2 — Portable runtime and system capability contracts

**Objective:** Prepare common workload and adapter interfaces before deployment.

**Work items:**
- Define OCI image and immutable artifact provenance contract.
- Define workload deployment contract, health/readiness, resources, scaling and termination.
- Define identity, secrets, key, object storage, relational persistence, event and telemetry adapter interfaces.
- Define policy-bundle signing and distribution.
- Define model manifest, model digest, provider/region restrictions and response validation.
- Define MCP capability registration, Gateway operation envelope and A2A task boundary.
- Define Orchestrator run-state, conditional transition, outbox/idempotency and evidence lifecycle.
- Define tenant-aware logging/trace redaction and data-retention controls.
- Add provider-independent contract and negative tests.

**Deliverables:** Adapter interface specifications; capability manifest schema; workload deployment baseline; policy/model provenance manifest; common conformance suite; threat-model updates and test fixtures.

**Exit gate:** Contracts reviewed; unit/contract tests pass; negative tests show missing identity, tenant mismatch, policy denial and Gateway outage cannot execute external operations.

### Phase 3 — AWS, Azure and self-hosted adapter implementation

**Objective:** Implement one provider profile at a time behind the common interfaces.

**Work items per profile:**
- Integrate workload identity and verify issuer/subject/audience/resource scope.
- Integrate runtime secret references and key operations.
- Integrate registry, signature verification and deployment identity.
- Integrate network/private connectivity and egress restrictions.
- Integrate PostgreSQL, object storage and event transport per workload profile.
- Integrate audit, metrics, traces, logs, alerting and retention.
- Implement backup/restore automation with separated least-privilege access.
- Publish provider capability manifest and adapter version.

**Deliverables:** Provider adapter packages/configuration templates; infrastructure-as-code modules with reviewable plan evidence; identity/secret tests; tenant-isolation/Gateway-bypass evidence; provider conformance report.

**Exit gate:** Profile passes common and provider-specific conformance in an isolated non-production account/subscription/cluster. Incomplete capabilities remain NOT_VERIFIED.

### Phase 4 — Staging / pre-production enablement

**Objective:** Verify integrated platform in a production-like non-production environment.

**Work items:**
- Provision only the approved staging landing zone using reviewed infrastructure-as-code and deployment identity.
- Deploy signed immutable application artifacts.
- Configure staging-only identities and secrets.
- Verify policy loading, IPL decisions, Orchestrator sequencing, model authorization and Gateway enforcement.
- Test tenant isolation and cross-enterprise denial.
- Test persistence, RLS, evidence storage, audit integrity and retention.
- Execute integration, load, failure-injection and network-bypass tests.
- Test backup/restore, rollback and recovery.
- Review dashboards, alert routes and runbooks.

**Deliverables:** Staging deployment record/artifact digests; configuration/policy versions; identity/secret/network reports; security and tenant-isolation E2E reports; SLO measurements; backup/restore and rollback evidence; independent staging acceptance.

**Exit gate:** All required staging controls pass and an independent reviewer accepts the exact candidate. Staging success does not authorize production.

### Phase 5 — Production readiness and controlled activation

**Objective:** Establish release authorization, accountable ownership and tested operations before production.

**Work items:**
- Complete production threat model and security assessment.
- Verify data residency, privacy, retention and key ownership.
- Complete vulnerability, SBOM, provenance and artifact-signature checks.
- Verify identity, least privilege, egress and secret rotation.
- Verify durable audit, evidence retention and backup integrity.
- Exercise RTO/RPO, restore, failover and incident response.
- Review SLOs, capacity, scaling, quotas, costs and alert thresholds.
- Obtain distinct application-security, IPL/governance, platform/SRE, enterprise identity, data and service-owner sign-offs as required.
- Approve change ticket, deployment window, canary/rollout and rollback criteria.
- Bind all approvals to the same source SHA, artifact digest, policy version and target.

**Deliverables:** Production readiness evidence manifest; independent security/operational acceptance; signed release record and approved change; deployment/rollback/incident runbooks; post-deployment monitoring plan.

**Exit gate:** Production readiness is explicitly APPROVED for the exact release candidate and target. Missing evidence or approval blocks deployment.

### Phase 6 — Multi-provider expansion and federation

**Objective:** Extend the same governed platform across enterprises and provider profiles.

**Work items:**
- Onboard a second provider using existing contracts and conformance tests.
- Compare capabilities and record non-portable dependencies.
- Add enterprise federation only where a signed business, data and trust agreement exists.
- Add cross-provider event/data exchange with explicit schema, minimization, residency and idempotency.
- Add deployment drift detection and adapter-version policy.
- Introduce workload mobility or cross-provider DR only after state/data consistency and key-access tests.
- Establish central posture reporting without pooling tenant payloads.

**Deliverables:** Cross-provider conformance comparison; federation trust agreements/data-flow approvals; recovery evidence; portability/exit strategy; enterprise onboarding/offboarding runbooks.

**Exit gate:** Each added provider/enterprise passes its own isolation and conformance acceptance; no blanket approval is inferred from another provider's result.

### Phase 7 — Continuous evolution and lifecycle governance

**Objective:** Keep architecture, adapters, policy, dependencies and operations secure and supportable.

**Work items:**
- Track provider API/service changes, regional availability, product lifecycle and deprecations.
- Re-test adapter conformance on runtime, SDK, Kubernetes and database upgrades.
- Review cloud cost/capacity using workload telemetry and approved budgets.
- Re-evaluate threat model and tenant isolation when integrations/data classes change.
- Rotate/revoke workload credentials and keys through tested lifecycle operations.
- Run periodic restore, incident, DR and rollback exercises.
- Review policy effectiveness, denial patterns, unauthorized attempts and evidence quality.
- Sunset unsupported adapters and workloads with migration/data-export plans.

**Deliverables:** Periodic architecture review, conformance reports, risk-register updates, SLO/recovery results and approved deprecation plans.

## 4. Cross-provider workstream matrix

| Workstream | AWS | Azure | Self-hosted | Shared acceptance |
|---|---|---|---|---|
| Landing zone | Organization/accounts/OUs | Management groups/subscriptions | Customer admin domains | Environment/tenant isolation |
| Human identity | IAM Identity Center/federation | Entra ID | Customer OIDC/IdP | MFA/role/scope review |
| Workload identity | IAM role federation/EKS identity | Managed identity/AKS Workload ID | OIDC workload identity | Invalid identity/scope negative tests |
| Secrets and keys | Secrets Manager/KMS | Key Vault/HSM | Secret manager/KMS/HSM | Rotation, revocation, access audit |
| Runtime | EKS or approved alternative | AKS or approved alternative | Kubernetes or approved alternative | Signed image, admission, health, rollback |
| Network | VPC | VNet | Segmented customer network | Default deny, private paths, egress/bypass tests |
| Persistence | RDS/Aurora, S3 | PostgreSQL, Blob | PostgreSQL, object store | RLS, isolation, digest and restore |
| Events | Selected AWS transport | Selected Azure transport | Customer broker | Schema, auth, idempotency and replay |
| Observability | CloudWatch/OTel | Azure Monitor/OTel | OTel/customer backend | Redaction, trace correlation, audit integrity |
| Recovery | Provider restore path | Azure restore path | Customer restore process | Measured RTO/RPO and independent verification |

## 5. Release and deployment state model

Use explicit states:

**PROPOSED → DESIGNED → REVIEWED → APPROVED_FOR_BUILD → IMPLEMENTED → CI_VERIFIED → STAGING_DEPLOYED → STAGING_ACCEPTED → PRODUCTION_READY → PRODUCTION_AUTHORIZED → DEPLOYED → OPERATIONALLY_ACCEPTED**

Alternative states: BLOCKED, REJECTED, ROLLBACK_REQUIRED, ROLLED_BACK and DEPRECATED.

Rules:
- Transitions require expected current version and evidence.
- A state cannot skip its prerequisites.
- CI_VERIFIED is not STAGING_ACCEPTED.
- STAGING_ACCEPTED is not PRODUCTION_READY.
- PRODUCTION_READY is not PRODUCTION_AUTHORIZED.
- A successful deployment command is not OPERATIONALLY_ACCEPTED.
- Failed verification moves the candidate to BLOCKED/REJECTED and preserves evidence.
- A changed candidate requires new evidence bound to its new commit/artifact digest.

## 6. Minimum evidence manifest

Each phase/deployment record should include:

- evidence ID;
- enterprise and tenant scope where applicable;
- environment and provider profile;
- component and control ID;
- source commit SHA and artifact digest;
- configuration version and policy bundle/version;
- result: PASS, FAIL, NOT_VERIFIED or NOT_APPLICABLE;
- evidence URI and SHA-256;
- verifier identity and timestamp;
- run/trace ID;
- approval reference where applicable;
- retention expiry.

Never place secret values, private keys, access tokens, raw authorization headers or sensitive prompts in the manifest.

## 7. Program-level success criteria

1. Each enterprise has an approved data classification and isolation tier.
2. Each provider adapter implements the same platform contracts and passes conformance.
3. Every workload has a verifiable identity and explicit resource scope.
4. Every model-provider call passes model execution authorization.
5. Every external tool operation passes IPL policy and the Gateway before external I/O.
6. Cross-tenant negative tests prove no unauthorized reads, writes, tool calls or context access.
7. State, evidence, knowledge and memory lifecycles remain distinct and auditable.
8. Signed artifacts/configuration are promoted by immutable digest.
9. Backup/restore and rollback meet the service owner's approved RTO/RPO.
10. Independent owners accept the exact environment and release before production authorization.
11. Customer data remains within approved residency and retention boundaries.
12. Provider exit, data export and migration are testable.

## 8. Current status and immediate next actions

**Current status: Phase 0 — architecture baseline in progress.**

Immediate sequence:
1. Review and approve ADR-CLOUD-001 and the system-wide reference architecture.
2. Complete enterprise/workload/data-classification/isolation inventory.
3. Assign architecture, IPL, security, platform, data, SRE and business owners.
4. Complete provider-specific AWS, Azure and self-hosted foundation ADRs.
5. Decide which provider profile and enterprise workload enters a non-production pilot first.
6. Only then prepare implementation branches and reviewed infrastructure-as-code plans.

No AWS account, Azure subscription, self-hosted cluster, service principal, identity federation, secret, key, cloud resource or production deployment has been created or changed by this roadmap.

## 9. Governance boundary

All implementation follows:

**Audit → Validate → Authorize → Execute → Verify**

Every external cloud operation—including resource creation, identity federation, secret provisioning, database/network changes and deployment—must pass IPL policy and the Tool Governance Gateway before execution. High-impact or irreversible changes require designated owner approval. Execution results must be validated and bound to immutable evidence before state is updated.

The implementation author cannot self-approve independent acceptance. Missing authority, evidence, scope or environment identity means the operation remains blocked.

---

*Planning document only. No cloud operations or deployments are executed by this roadmap.*
