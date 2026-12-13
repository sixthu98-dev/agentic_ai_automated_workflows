# Physical AI and Edge AI — System Architecture Specification

**Document type:** Architecture Specification  
**Status:** Proposed — draft for review  
**Related ADR:** [Distributed Intelligence Architecture: On-Device, Edge, Cloud and Hybrid Inference](on-device-edge-cloud-inference-governance.md)  
**Governance:** Fail closed at governed inference and action boundaries  
**Implementation scope:** Documentation only; no runtime, model, device, network, cloud or actuator changes are authorized

## 1. Purpose

This specification defines how Physical AI and Edge AI fit into the repository's system architecture without conflating application behavior, compute placement, governance authority, or physical actuation.

It establishes:

- the conceptual distinction between Physical AI and Edge AI;
- logical component responsibilities across device, edge, cloud and hybrid execution;
- IPL, Stateful Orchestrator, model-execution authorization and Tool Governance Gateway boundaries;
- model, policy, identity, data and state integrity requirements;
- physical-action safety and offline continuity requirements;
- evidence and acceptance criteria for architecture and future implementation.

This specification is technology-neutral. It does not select a hardware platform, model family, inference engine, robotics stack, cloud service or deployment topology.

## 2. Terminology and classification

Physical AI and Edge AI describe different dimensions of a system.

| Dimension | Physical AI | Edge AI |
|---|---|---|
| Core question | What does the AI interact with? | Where does the AI run? |
| Architectural meaning | AI perceives and reasons about the physical environment and may participate in physical action through embodied systems | AI inference executes near the source of data on a device, site, facility or regional edge system |
| Required characteristics | Physical-world interaction; sensing and a defined relationship to physical action | Local or near-source compute placement |
| Optional characteristics | Cloud-assisted training, coordination or analytics | Sensors, actuators and physical control |
| Does the label grant authority? | No | No |

The two dimensions are orthogonal, not competing categories:

1. An edge camera performing local detection without controlling physical equipment is Edge AI but need not be Physical AI.
2. A robot using onboard inference for perception and bounded motion is both Physical AI and Edge AI.
3. A physical system may use cloud services for training, fleet analytics or approved coordination while keeping time-critical control local.
4. A Physical AI system may use a nearby edge service rather than compute mounted on the device itself.

A system must therefore declare both its interaction profile and its compute-placement profile. Neither label is an authorization decision or a safety classification.

## 3. Architecture principles

1. **IPL is the system-wide intelligence and governance substrate.** It evaluates goals, context, evidence, identity, policy, risk and decision boundaries. It is not an inference runtime, device controller, provider adapter or Orchestrator.
2. **The Stateful Orchestrator owns execution lifecycle and sequencing.** It coordinates task dispatch, placement execution, retries, state transitions and result handling after the required authorization is obtained.
3. **Model inference authorization and tool authorization are separate.** The Model Execution Authorization Boundary controls inference dispatch. The Tool Governance Gateway controls external MCP, API, device and operational-tool calls before execution.
4. **Physical actuation is a separate trust boundary.** A model result, confidence score or inference authorization does not authorize an actuator command.
5. **Deterministic local safety controls remain authoritative.** Independent interlocks and domain-approved safety mechanisms constrain or inhibit physical actions regardless of model output or cloud availability.
6. **Database is the persistence substrate.** It stores events, evidence references, facts, state, run state, versions and audit records. Persistence does not make the database an identity, policy or governance authority.
7. **Missing, stale, expired, mismatched or unverifiable evidence means DENY** for governed inference and action paths.
8. **Placement does not imply permission.** Local availability, network proximity, device ownership or model confidence must not bypass IPL policy.

## 4. Logical architecture

The architecture is composed of independently governed responsibilities. Deployment may colocate components, but colocation must not collapse their authority or trust boundaries.

Physical environment and operational assets  
→ Sensors and data acquisition  
→ Input validation, timestamping and provenance  
→ On-device and/or edge inference  
→ IPL decision and execution-envelope validation  
→ Stateful Orchestrator lifecycle and dispatch  
→ Model Execution Authorization Boundary  
→ Approved model runtime at the selected placement  
→ Response validation and evidence capture  
→ If an operational action is requested: a new action decision  
→ Tool Governance Gateway pre-execution authorization  
→ Local deterministic interlocks and actuator enforcement  
→ Outcome verification and state update  
→ Event, evidence, state and audit persistence  
→ Approved synchronization and feedback

Cloud services may support model training, evaluation, registry, distribution, cross-site analytics and approved knowledge consolidation. Cloud availability does not create authority to override a local safety envelope.

## 5. Component responsibility boundaries

| Component or domain | Responsibility | Must not become |
|---|---|---|
| Physical device / operational asset | Sensors, local runtime, hardware-specific constraints and local safety enforcement | Independent system-wide policy authority |
| On-device inference runtime | Execute an approved model within device resource and policy bounds | A tool-authorization authority |
| Edge runtime | Site-level aggregation, inference and coordination under registered identity and scope | A privileged controller merely because it is network-near |
| Cloud model services | Training, evaluation, registry, distribution and approved fleet analytics | An implicit production execution or actuation grant |
| IPL | Goals, context, policy, identity, evidence quality, risk and decision boundaries | Agent, inference engine, Orchestrator or database |
| Stateful Orchestrator | Workflow lifecycle, sequencing, placement execution, retry and run-state coordination | Policy authority or permission bypass |
| Model Execution Authorization Boundary | Bind inference dispatch to verified identity, tenant, task, model, placement, request and policy | Authorization for physical or external-tool action |
| Tool Governance Gateway | Pre-execution allow/deny/modify/escalate for external tools and operational actions; validate results after execution | A replacement for IPL decision-making or local safety interlocks |
| Local safety enforcement | Independent limits, interlocks, safe-state behavior and actuator inhibition | Probabilistic model reasoning |
| Persistence services | Store events, evidence references, state, versions and audit records | Source of identity or policy truth |

## 6. Execution and authorization contracts

### 6.1 Inference request

An inference request must be bound to at least:

- tenant and registered workload/device identity;
- environment and permitted resource scope;
- workload, task and input-data classification;
- requested placement: on-device, edge, cloud or an explicitly approved hybrid route;
- provider, model identifier, model version and immutable artifact digest;
- runtime and hardware compatibility profile;
- policy identifier/version and validity interval;
- request or input digest and trace/correlation context.

IPL evaluates the request and applicable decision boundaries. The Orchestrator dispatches only after the relevant model-execution authorization has been obtained and validated.

### 6.2 Action request

When inference output proposes an external or physical action, the system must treat that output as untrusted input to a separate decision.

The action path must:

1. validate result schema, type, bounds, freshness and provenance;
2. validate the inference authorization and current policy envelope;
3. evaluate the requested action's identity, tenant, scope, risk, impact and reversibility;
4. obtain the IPL decision for the specific action;
5. pass the operation through the Tool Governance Gateway before execution;
6. enforce local deterministic interlocks and actuator constraints;
7. validate the tool/device response and independently observe the action outcome;
8. persist the decision, evidence reference, result and state transition.

A Model Execution Authorization grant is not a Tool Governance Gateway grant. A Tool Governance Gateway grant is not permission to select an arbitrary model or execution placement.

### 6.3 Decision outcomes

Governed boundaries support ALLOW, DENY, MODIFY and ESCALATE outcomes. Ambiguous, missing or unverifiable inputs fail closed. Human approval is reserved for defined escalation cases; it is not a substitute for deterministic policy checks on every routine operation.

## 7. Placement and routing

### 7.1 On-device

Use on-device inference when device-local latency, connectivity, privacy, resource and integrity requirements justify it. The device must validate input freshness, sensor health, model identity, policy validity and resource limits.

### 7.2 Edge

Use edge inference for site-level aggregation, shared local context or workloads that benefit from nearby compute. Edge identity and tenant/site scope must be verified independently. Network proximity is not an authorization signal.

### 7.3 Cloud

Use cloud services for workloads that require centralized resources or fleet-wide coordination, subject to data classification, residency, access and purpose constraints. Training approval does not imply inference authorization or deployment approval.

### 7.4 Hybrid

A hybrid route must be explicitly selected and auditable. Routing policy must bind allowed placements, data movement, provider/model/runtime combinations, tenant scope, latency limits and failure behavior.

No route may silently fail over to a less constrained provider, model, region, tenant or placement. An unavailable or denied route remains denied unless a separately authorized alternative is selected.

## 8. Identity, policy and artifact integrity

### 8.1 Workload identity

Every device, edge service, Orchestrator workload and cloud service must use a registered identity with a defined issuer, subject, audience, tenant, environment and resource scope. Authentication establishes identity, not permission.

### 8.2 Signed policy envelope

For approved offline execution, a locally verifiable envelope must bind:

- tenant, device/workload identity and environment;
- allowed tasks, data classes and action classes;
- model digest/version and runtime profile;
- policy identifier/version and trusted issuer/key identifier;
- issue time, not-before time, expiry and maximum offline duration;
- defined degraded-mode and safe-state behavior.

Invalid signature, unknown key, identity or scope mismatch, rollback, revocation, expiry or ambiguous trusted-time verification must deny governed execution or enter the declared safe/degraded mode. No implicit grace period or indefinite offline authorization is permitted.

### 8.3 Model and runtime integrity

Model artifacts and runtime packages are untrusted until verified. Verify immutable digest, signature, trusted signer, compatibility, manifest, schema, runtime profile and rollback constraints before installation and activation.

A valid signature proves artifact provenance/integrity only. It does not prove model correctness, safety, policy approval or permission to actuate.

## 9. Physical safety and offline operation

Physical action must be bounded by a domain-approved safety case and independent local protective controls. The system must define the permitted action envelope, rate/force/position/energy or equivalent domain limits, emergency and safe-state behavior, and the independent enforcement point. Numerical limits belong to the relevant domain owner; this specification does not invent universal thresholds.

For each deployment, define normal, degraded, disconnected, air-gapped and recovery modes. Specify which functions continue, which are suspended, local buffer limits, trusted-time requirements, revocation behavior, recovery and event reconciliation.

Fail-closed behavior must not disable independent protective functions. If the policy envelope becomes invalid or unverifiable, the governed workload transitions to its documented safe/degraded state while deterministic protective mechanisms remain available.

## 10. Latency and performance contract

Measure workload-specific end-to-end latency, not a generic “edge” or “on-device” assumption. At minimum, record:

- acquisition, timestamping and preprocessing;
- model queueing and inference;
- IPL decision and authorization;
- Orchestrator dispatch and scheduling;
- response validation and, where relevant, Gateway authorization;
- actuator acknowledgement and outcome observation.

Report p50, p95, p99 and maximum observed latency, throughput, late/dropped input rate, resource use, thermal/power behavior and measurement window. The domain owner must supply approved thresholds and representative test conditions before acceptance.

## 11. State, evidence and audit

Maintain correlated, versioned records for source provenance, workload identity, placement decision, policy version, model digest, runtime, inference metadata, action request, IPL decision, Gateway decision, interlock result, observed outcome, latency and state transition.

Keep the following concepts distinct:

- Data is not automatically a Fact.
- Facts are not automatically Evidence.
- Evidence is not automatically validated Knowledge.
- Knowledge is not Memory.
- Memory is not Conversation History or execution State.
- Database is the persistence substrate for these records, not their semantic authority.

Persist evidence references and required metadata with trace/correlation identifiers. Do not treat an event's existence, a model's confidence or an application log as proof that a physical action succeeded. Where actuation is in scope, observe the actuator or operational boundary independently.

## 12. Diff integrity and change-state verification

Configuration, policy, model manifests, runtime packages and architecture documents are controlled artifacts. Their declared contents must be distinguished from actual repository and execution state.

The change-verification chain is:

Declared intent  
→ Reviewable patch/diff  
→ Feature-branch and worktree state  
→ Commit/tree/blob identity  
→ Pull-request base/head comparison  
→ CI evidence bound to the exact commit  
→ Where deployment is separately authorized, target-environment and runtime evidence

A file containing the expected text is not proof that the change was applied, committed, tested or deployed. A Git patch must identify the changed path and actual content delta. For a new file, an all-zero old blob can be valid because no previous file existed; the new blob and hunk content must still be present. Both old and new blob identifiers being zero, without a content hunk, do not establish a committed change.

The detailed repository evidence rules are defined in [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md).

## 13. Acceptance criteria

| ID | Acceptance criterion | Required evidence | Failure behavior |
|---|---|---|---|
| PA-01 | Physical AI / Edge AI classification | Workload inventory states interaction profile and compute placement separately | Reject ambiguous or conflated classification |
| PA-02 | Governed placement and routing | Approved placement matrix, policy binding and negative tests for silent fallback | Deny unauthorized or ambiguous route |
| PA-03 | Identity and policy enforcement | Positive/negative identity tests; signed-envelope scope, expiry, revocation and trusted-time tests | Fail closed |
| PA-04 | Model/runtime integrity | Signature, digest, compatibility, downgrade and rollback evidence | Reject installation or activation |
| PA-05 | Latency and local continuity | Workload-specific p50/p95/p99/max report and partition/recovery evidence | Reject workload acceptance when approved limits are unmet |
| PA-06 | Zero unauthorized actuation | Negative action tests plus independent actuator-boundary telemetry proving no unauthorized command | Any unauthorized actuation is a critical acceptance failure |
| PA-07 | Auditable state and outcomes | Correlated event trail, state-version checks and independent outcome evidence | Reject incomplete or inconsistent evidence |
| PA-08 | Repository diff integrity | Valid patch, branch/base/head comparison, exact commit and file verification | Reject if declared intent cannot be tied to actual committed state |
| PA-09 | CI/runtime evidence separation | CI result bound to exact source SHA; runtime evidence identifies target environment and independent verifier | Do not promote CI success into deployment or production authorization |

## 14. Verification levels

- **Unit and contract:** schemas, classification, policy, identity, routing and state-transition contracts.
- **Integration:** device-to-edge, edge-to-IPL, Orchestrator-to-model boundary and Gateway-to-actuator boundary.
- **Fault injection:** partitions, clock uncertainty, resource exhaustion, storage failure, policy/key service outage and interrupted updates.
- **Security:** spoofed identity, cross-tenant access, replay, model tampering, downgrade and unauthorized action attempts.
- **Operational:** representative load, thermal/power conditions, recovery, monitoring and staged rollback.
- **Independent acceptance:** domain, security and runtime owners verify the exact source, model, policy, hardware/runtime profile and target environment.

CI success proves only the checks that ran against the stated source and test target. It does not establish real-device safety, deployment, or production authorization.

## 15. Relationship to repository architecture

This specification extends the existing distributed-inference ADR and the M3 Multi-Platform Workload Identity and Isolated Runtime Architecture. It does not replace either document.

- IPL remains the system-wide intelligence and governance substrate.
- Stateful Orchestrator remains responsible for execution lifecycle and sequencing.
- Model inference authorization remains separate from Tool Governance Gateway authorization.
- Database remains a persistence substrate.
- Missing, expired, mismatched or unverifiable evidence remains DENY.
- CI success remains distinct from runtime acceptance and production authorization.

## 16. Non-goals and implementation boundary

This document does not authorize runtime code changes, model deployment, credential provisioning, device control, actuator operation, cloud resource creation, production activation or changes to the default branch.

Any implementation must be proposed on a separately governed feature branch, with source review, explicit acceptance criteria, reproducible CI evidence and independent review before merge or deployment.

## References

- [SolidRun — Physical AI vs. Edge AI: Same but Different](https://www.solid-run.com/blog/solidrun-physical-ai-vs-edge-ai/)
- [Distributed Intelligence Architecture ADR](on-device-edge-cloud-inference-governance.md)
- [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md)
- [M3 Multi-Platform Workload Identity and Isolated Runtime Architecture](../m3-multiplatform-identity-runtime-architecture.md)
