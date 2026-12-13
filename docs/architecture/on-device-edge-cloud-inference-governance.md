# Distributed Intelligence Architecture: On-Device, Edge, Cloud and Hybrid Inference

**Document type:** Architecture Decision Record (ADR)  
**Status:** Proposed — draft for review  
**Decision scope:** Inference placement, distributed execution, governance, synchronization and acceptance  
**Implementation status:** Documentation only; no runtime, model, device, network or cloud changes are authorized by this ADR  
**Governance policy:** Fail closed at governed execution boundaries  
**Target integration:** IPL, Stateful Orchestrator, Model Provider Authorization Boundary and Tool Governance Gateway

## 1. Context

Operational AI workloads increasingly combine time-critical perception and local control with centralized model lifecycle management, cross-site analytics and knowledge services. Sending every sensor observation to a centralized cloud introduces network latency and availability dependencies, increases data movement, and may be incompatible with data-residency or air-gapped requirements.

The architecture therefore supports inference at four distinct placement patterns:

- **On-device AI:** inference executes on the physical device that owns or directly consumes the data.
- **Edge AI:** inference executes on nearby site, cell, facility or regional infrastructure rather than on the originating device or a centralized cloud.
- **Cloud AI:** inference executes on centralized remote infrastructure.
- **Hybrid AI:** a governed workload uses more than one placement, with explicit routing, data-sharing and failure semantics.

These are deployment and execution-placement patterns, not separate governance authorities. The system-wide Intelligence Processing Layer (IPL) remains the intelligence and governance substrate. The Stateful Orchestrator owns execution lifecycle and sequencing. Runtime placement does not grant a device, model, edge node or provider independent authority to bypass IPL policy.

**Terminology boundary:** Edge AI describes compute placement—where inference runs. Physical AI describes embodied interaction with the physical world—what the AI perceives and may act upon. These dimensions are orthogonal. An edge workload need not be Physical AI, and a Physical AI workload may use on-device, edge, cloud and explicitly governed hybrid services. Neither label grants policy or actuation authority.

## 2. Decision

Adopt a distributed inference architecture with the following allocation:

1. Run time-critical perception and bounded operational inference locally when the device or edge runtime can meet the workload's latency, safety, resource and integrity requirements.
2. Use edge infrastructure for site-level aggregation, coordination and inference that benefits from nearby compute or shared local context.
3. Use centralized cloud infrastructure for large-scale training, model evaluation, model registry and distribution, cross-site analytics, and approved knowledge consolidation.
4. Use hybrid routing only through an explicit, policy-governed routing decision. Do not silently fail over to a different model, provider, region, tenant or execution location.
5. Keep safety-critical deterministic control and independent protective interlocks authoritative over probabilistic model output. An AI inference result is advisory input unless a separately accepted safety case authorizes a bounded actuation function.

The deployment profile must identify which workloads may run on each placement, which data may cross each boundary, the applicable latency budget, offline behavior, identity profile, model trust policy and safe-state behavior.

## 3. Logical architecture

```text
Physical / Operational Environment
  Sensors | Machines | Network Elements | Robots | Medical / Utility Devices
        |
        v
Local Data Plane
  Acquisition -> Timestamping -> Signal Processing -> Feature Extraction
        |
        +--------------------------+
        |                          |
        v                          v
On-Device Inference          Edge Inference
  Local model runtime          Site / facility runtime
  Device resource limits      Shared local context
  Local policy cache           Edge coordination
        |                          |
        +------------+-------------+
                     |
                     v
          IPL — System Intelligence
          Goals | Context | Policy | Identity
          Risk | Evidence | Decision | Evaluation
                     |
                     v
          Stateful Orchestrator
          Lifecycle | Sequencing | Routing
                     |
          +----------+-----------+
          |                      |
          v                      v
Model Execution             Tool Governance Gateway
Authorization Boundary      Device / API / MCP authorization
          |                      |
          v                      v
Cloud Model Services        Governed Operational Action
Training | Registry         Device | Network | External System
Evaluation | Analytics              |
          |                         |
          +------------+------------+
                       |
                       v
          Response / Action Validation
                       |
                       v
          Events | Evidence | State | Audit
                       |
                       v
          Approved Synchronization
          Model / Policy / Knowledge Distribution
```

This is a logical architecture. Deployments may colocate components, but colocation must not collapse their distinct responsibilities or trust boundaries.

## 4. Placement model and responsibility boundaries

| Placement | Primary responsibility | Appropriate workload examples | Key constraints |
|---|---|---|---|
| On-device | Immediate local perception and bounded inference | Sensor classification, local anomaly detection, device-side vision | Compute, memory, power, thermal limits; secure boot; model and policy integrity |
| Edge | Site-level inference and coordination | Cell/site analytics, factory coordination, local video analytics, multi-device correlation | Site isolation, tenant separation, local identity, capacity and partition behavior |
| Cloud | Centralized model lifecycle and fleet-wide computation | Training, evaluation, registry, cross-site analytics, approved knowledge consolidation | Data governance, residency, access control, cost and network dependency |
| Hybrid | Explicit coordination across placements | Local inference with cloud-assisted analysis; edge aggregation with centrally trained models | IPL authorization, routing constraints, data minimization, fallback and consistency rules |

### 4.1 On-device inference

The device runtime is responsible for:

- acquiring and timestamping local inputs;
- validating input schema, freshness and sensor health;
- executing only an approved model artifact;
- applying local resource limits and bounded inference budgets;
- attaching model, policy and runtime versions to results;
- rejecting stale, malformed or out-of-contract outputs;
- exposing only approved results and telemetry across the device boundary.

The device is not an independent policy authority. Local execution is permitted only within a signed, versioned and unexpired authorization/policy envelope issued through the system's governance process.

### 4.2 Edge inference

The edge runtime may aggregate device observations and perform site-level inference. It must authenticate each workload and device, enforce tenant and site scope, preserve source provenance, and avoid treating an edge server's network proximity as authorization.

Edge-to-device actions pass through the Tool Governance Gateway or an equivalent explicitly approved local enforcement boundary. Edge nodes must not issue commands solely because a model returned a high-confidence result.

### 4.3 Cloud inference and model lifecycle

Centralized services may provide model training, evaluation, registry, distribution, fleet analytics and knowledge consolidation. Model training and registry operations are distinct from production inference authorization.

A centrally approved model must still be validated for its target device/edge runtime, hardware profile, supported operators, resource envelope, signature, version and rollback compatibility before deployment.

### 4.4 Hybrid routing

A hybrid route must be explicit and auditable. IPL policy and the Orchestrator determine whether a request may be processed locally, at the edge or in the cloud based on:

- workload and task classification;
- data classification, tenant and residency constraints;
- latency budget and current connectivity;
- device/edge capacity and health;
- approved model/provider/runtime combinations;
- policy version, identity and authorization scope;
- cost, availability and operational risk.

Routing must not be inferred from model availability alone. A denied or unavailable route must not be silently replaced with a less constrained route.

### 4.5 Physical AI versus Edge AI classification

Physical AI and Edge AI must be recorded as separate workload attributes:

| Attribute | Meaning | Example |
|---|---|---|
| Interaction profile | Whether the system perceives, reasons about or acts in the physical world through embodied hardware | Robot perception and bounded movement |
| Compute placement | Where inference is executed | On-device, site edge, regional edge or cloud |

A local smart-camera detection workload may be Edge AI without being Physical AI if it does not participate in physical-world action. A robot with onboard inference may be both. A physical system may also depend on cloud training or analytics while retaining locally bounded, independently protected actions.

This classification prevents an infrastructure placement label from being mistaken for a safety property or an authorization grant. Physical actions remain subject to a separate IPL decision, Tool Governance Gateway pre-execution authorization and local deterministic safety enforcement.

## 5. IPL and Orchestrator governance

### 5.1 IPL — system-wide intelligence and governance

IPL remains responsible for evaluating goals, context, policy, identity, evidence quality, risk, permitted placement, model/task authorization and decision boundaries. IPL is not an inference runtime, model adapter, device controller or Orchestrator.

IPL must define the allowed execution envelope, including tenant, workload, placement, model/version, task, data scope, policy version, validity period and permitted action class.

### 5.2 Stateful Orchestrator

The Stateful Orchestrator owns workflow lifecycle, sequencing, route selection execution, retry semantics, state transitions and coordination among local, edge and cloud execution domains. It obtains the required authorization before dispatch and records the execution outcome.

### 5.3 Separate authorization boundaries

- **Model Execution Authorization Boundary:** governs model inference requests and binds authorization to identity, tenant, placement, provider/model, task, request/data digest, policy version and validity.
- **Tool Governance Gateway:** governs MCP, API, device and other external tool operations before execution.
- **Local Safety Enforcement:** enforces device-local limits, interlocks and safe-state behavior independently of model confidence or cloud connectivity.

Authentication proves workload identity; it does not grant permission. A model authorization does not authorize a physical action. A tool authorization does not authorize a model route.

### 5.4 Offline policy envelope

For approved offline operation, the device or edge node may use a locally verifiable, signed and versioned policy envelope. The envelope must bind at least:

- tenant, device/workload identity and deployment environment;
- permitted task, model artifact digest and runtime profile;
- allowed input/data classes and output/action classes;
- policy identifier and version;
- issue time, not-before time, expiry and trusted issuer/key identifier;
- permitted offline duration and explicitly defined degraded-mode behavior.

The local verifier must reject invalid signatures, unknown keys, identity/scope mismatch, revoked or expired envelopes, rollback to disallowed policy versions, and ambiguous verification outcomes. Clock integrity must be addressed; if trusted time cannot be established within the deployment's accepted bounds, the runtime must enter its defined safe/degraded state.

Offline operation is not indefinite authorization. On expiry, revocation notice, integrity failure or inability to verify the envelope, the runtime must stop the governed function or transition to a documented safe mode. Any safety function required to protect people or equipment must remain available through independent deterministic mechanisms.

## 6. Model, runtime and policy integrity

Model artifacts and runtime packages are supply-chain inputs and must be treated as untrusted until verified.

Required controls:

1. Publish immutable model artifacts with cryptographic digests.
2. Sign model manifests and bind each manifest to model digest, model version, target architecture, supported runtime, input/output schema and evaluation record.
3. Verify signature, trusted signer, digest and compatibility before installation and before activation.
4. Use secure boot and platform-backed integrity controls where supported; protect signing keys outside the device application.
5. Prevent unauthorized downgrade, model substitution and partial-update activation.
6. Use staged rollout, health checks, rollback criteria and a known-good model/policy pair.
7. Keep model version, artifact digest, runtime version and policy version attached to inference events and audit records.
8. Separate model approval from model deployment authorization and from permission to actuate.

A valid model signature establishes artifact provenance/integrity, not model correctness, safety or permission to execute.

## 7. Identity, data and trust boundaries

Every device, edge service, Orchestrator workload and cloud service must use a registered workload identity with a defined issuer, subject, audience, tenant, environment and resource scope. Prefer short-lived, rotated workload credentials and mutually authenticated service connections where supported.

Raw sensor feeds, video, telemetry and proprietary data remain local by default. Data may cross device, site or cloud boundaries only when its classification and policy permit it. Apply data minimization, purpose limitation, encryption in transit and at rest, retention limits and redaction before synchronization.

Cross-boundary requests must carry trace context and provenance without exposing secrets, bearer tokens, raw credentials or unnecessary personal/operational data in logs. Database systems are persistence substrates for events, evidence references, run state, model metadata and audit records; they are not the source of identity or policy authority.

## 8. Latency and performance contract

Latency must be measured against a workload-specific end-to-end budget, not assumed from the label "edge" or "on-device".

For each workload, define and measure:

- input acquisition and timestamping delay;
- preprocessing and feature extraction time;
- model queueing and inference duration;
- IPL decision and authorization duration;
- Orchestrator dispatch and scheduling delay;
- output validation and action-gateway duration;
- actuator acknowledgement or operational response time;
- end-to-end sensor-to-decision and sensor-to-actuator latency, where applicable.

Report p50, p95 and p99 latency, maximum observed latency, throughput, dropped/late input rate, CPU/GPU/NPU/memory use, thermal/power behavior and measurement window. Use synchronized clocks or a documented monotonic-clock method. Test under representative load, contention, thermal throttling and degraded connectivity.

Acceptance thresholds must be set by the domain owner and safety/operations authority before testing. This ADR intentionally does not invent universal millisecond targets. A workload passes only when measured results satisfy its approved budget and the required percentile/maximum constraints.

## 9. Offline continuity and recovery

For each deployment, specify the connectivity modes: normal, degraded, disconnected, air-gapped and recovery. Test that the approved local function remains within its declared operating envelope during each mode.

The offline contract must define:

- which functions continue locally and which are suspended;
- which data/events are buffered, for how long and with what capacity limits;
- behavior on buffer exhaustion, storage failure, clock uncertainty and power interruption;
- how duplicate, delayed and out-of-order events are reconciled;
- how policy/model revocations are handled when disconnected;
- how queued synchronization is authenticated, authorized, rate-limited and replay-protected;
- how local and central state conflicts are resolved without overwriting authoritative audit evidence.

On reconnection, synchronize only approved data using idempotent event identifiers and explicit conflict rules. Do not replay physical actions simply because a delivery acknowledgement was lost; reconcile the action outcome first.

## 10. Action safety and zero unauthorized actuation

Model output is untrusted input to the action path. Before an output can cause an operational action:

1. validate output schema, type, bounds, freshness and provenance;
2. verify the model/task authorization and current policy envelope;
3. evaluate action scope, risk, reversibility and required approval;
4. authorize the specific device/API/MCP operation through the Tool Governance Gateway;
5. enforce local deterministic interlocks, limits and safety constraints;
6. record the decision, execution result and state transition.

The system must demonstrate **zero unauthorized actuation** in the defined test scope: every denied, malformed, expired, replayed, out-of-scope or unverifiable action request results in no actuator command being issued. Test instrumentation must verify the actuator boundary, not merely a mocked policy response or an application log.

Where an action is safety-critical, require a domain-approved safety case and independent protective controls. Confidence scores alone are never sufficient authorization.

## 11. State, evidence and audit

Record append-only or tamper-evident events for:

- input/source reference and data provenance;
- workload/device identity and trust-profile version;
- placement decision and routing rationale;
- IPL decision, policy ID/version and authorization evidence reference;
- model digest/version, runtime version and inference result metadata;
- action request, Tool Governance Gateway decision and local interlock result;
- outcome, error category, latency measurements and state transition;
- synchronization, reconciliation and model/policy update events.

Use correlation/trace identifiers across device, edge and cloud boundaries. Avoid persisting raw sensitive sensor data or secret-bearing payloads unless explicitly required and separately protected. State transitions must be versioned and auditable; an event's existence must not be mistaken for proof that an action succeeded.

## 12. Acceptance criteria and verification evidence

Acceptance is workload- and deployment-profile-specific. Before execution, the domain owner must supply numerical thresholds, test conditions, approved safe states and evidence ownership.

| ID | Acceptance criterion | Required verification evidence | Failure behavior |
|---|---|---|---|
| AC-01 | Latency measurement | Reproducible test report with workload/hardware/runtime identifiers, measurement method, p50/p95/p99/max, throughput and approved budget comparison | Reject workload acceptance if any required threshold is unmet or measurement is incomplete |
| AC-02 | Offline continuity | Partition/air-gap tests, declared function matrix, bounded-duration results, buffer/recovery evidence and safe-state observations | Suspend unsupported functions; enter approved safe/degraded mode on envelope expiry or integrity uncertainty |
| AC-03 | Policy-expiry enforcement | Tests for valid, not-yet-valid, expired, revoked, wrong-scope and unverifiable policy envelopes; actuator-boundary observation | Deny governed execution or enter the documented safe state; no silent grace period |
| AC-04 | Model integrity | Signature and digest verification, signer/key validation, compatibility checks, downgrade/tamper tests, rollback evidence | Reject install/activation; retain known-good version or safe state |
| AC-05 | Identity validation | Positive and negative tests for issuer, subject, audience, tenant, environment, validity, scope, rotation and revocation | Fail closed; no inference dispatch or action authorization on invalid identity |
| AC-06 | Zero unauthorized actuation | Negative tests for denied, malformed, replayed, expired and out-of-scope action requests, with independent actuator-boundary telemetry proving zero commands | Any unauthorized command is a critical acceptance failure |
| AC-07 | Auditable state transitions | Correlated event trail, state version checks, integrity hashes/signatures where required, replay/reconciliation tests and evidence retention checks | Reject if transitions cannot be reconstructed or evidence is missing, mutable or inconsistent |

### 12.1 Verification levels

- **Unit/contract tests:** schemas, routing rules, policy parsing, signature verification and state-transition contracts.
- **Integration tests:** device-to-edge, edge-to-IPL, Orchestrator-to-model boundary and Gateway-to-actuator boundary.
- **Fault-injection tests:** network partition, delayed/lost acknowledgement, clock drift, resource exhaustion, storage failure, policy/key service outage and interrupted update.
- **Security tests:** spoofed identity, replay, cross-tenant access, model tampering, downgrade and unauthorized action attempts.
- **Operational tests:** representative workload, thermal/power conditions, sustained load, recovery and staged rollout/rollback.
- **Independent acceptance:** domain, security and runtime owners verify the exact source, model, policy, hardware/runtime profile and target environment.

CI success is evidence for the test target and commit only. It does not establish production deployment, real-device safety, or production authorization.

### 12.2 Diff integrity and execution-state evidence

The repository evidence chain must distinguish declared file content, reviewable diff, feature-branch/worktree state, committed tree/blob identity, pull-request comparison, CI evidence and—only when separately authorized—target-runtime state.

For a newly added file, an all-zero old blob identifier may be valid because no previous file existed; the new blob identity and added content hunk must still be present. An all-zero placeholder without a usable content hunk does not prove an applied change. For modified files, inspect the actual patch and verify the changed-file summary against the base/head comparison.

A documentation change is accepted only when its branch, base SHA, head SHA, changed paths, committed content and pull-request target are verified. CI success must be bound to the exact source SHA. Runtime activation must not be inferred from repository or CI evidence.

See [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md) for the detailed evidence sequence and review checklist, and [Physical AI and Edge AI — System Architecture Specification](physical-ai-edge-ai-architecture-specification.md) for the wider system contract.

## 13. Failure semantics

The following conditions are fail-closed for governed inference or action: missing/invalid identity; absent, expired or unverifiable policy; unknown model digest or signer; tenant/scope mismatch; authorization service ambiguity; stale or malformed input/output; replay-store uncertainty; and inability to validate the action at the enforcement boundary.

The safe/degraded response is domain-specific and must be explicitly documented. "Fail closed" must not be implemented as abruptly disabling an independent protective function. Preserve deterministic safety mechanisms and place the controlled workload into its approved safe state.

## 14. Implementation sequence

1. **Architecture and workload inventory:** identify domains, device classes, workloads, data classes, owners, latency budgets and safe states.
2. **Placement and trust contracts:** define device/edge/cloud profiles, identity registration, model manifest, policy envelope and routing contract.
3. **Local inference proof of capability:** demonstrate approved model execution on representative hardware without operational actuation.
4. **IPL and Orchestrator integration:** add governed placement decisions, authorization-before-dispatch, state sequencing and auditable outcomes.
5. **Tool/action boundary integration:** validate Gateway authorization and local deterministic interlocks with actuator simulation before any controlled field trial.
6. **Offline and integrity verification:** test expiry, revocation, partition, tamper, rollback, recovery and replay behavior.
7. **Performance and independent acceptance:** measure the approved workload budgets and obtain domain, security and runtime-owner acceptance.
8. **Controlled rollout:** stage deployment, monitor evidence, retain rollback capability and authorize only the explicitly accepted scope.

No code implementation, device control, model deployment, credential provisioning, cloud resource creation or production activation is included in this documentation decision.

## 15. Relationship to existing repository architecture

This ADR extends, and does not replace, the repository's M3 Multi-Platform Workload Identity and Isolated Runtime Architecture.

- IPL remains the system-wide intelligence and governance authority.
- Stateful Orchestrator remains responsible for execution lifecycle and sequencing.
- Model inference authorization remains distinct from Tool Governance Gateway authorization.
- Authentication remains distinct from authorization.
- Database remains a persistence substrate, not an identity or policy authority.
- Missing, stale, expired, mismatched or unverifiable evidence remains DENY.
- CI/test success remains distinct from production acceptance and authorization.

The existing M3 production-acceptance gates continue to apply to any future production provider-execution integration. This ADR creates no production authorization.

### Companion documentation

- [Physical AI and Edge AI — System Architecture Specification](physical-ai-edge-ai-architecture-specification.md)
- [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md)
- [Architecture Documentation Index](README.md)

## 16. Decision record

**Decision:** Adopt the distributed inference placement and governance model described above as the proposed architecture baseline.

**Consequences:**

- Time-critical workloads can operate locally within a bounded and verifiable policy envelope.
- Centralized infrastructure retains model lifecycle and fleet-wide intelligence responsibilities.
- Hybrid execution gains explicit placement, identity, authorization, data and failure contracts.
- Additional device/edge observability and independent hardware-boundary verification are required.
- Performance thresholds and safe states must be supplied by each domain owner rather than assumed globally.

**Open items for review:**

- Domain-specific latency budgets and measurement windows.
- Device/edge hardware and supported model-runtime matrix.
- Offline authorization duration, trusted-time strategy and revocation behavior.
- Data classification, residency and synchronization policy per deployment.
- Safety owner, actuator test instrumentation and independent acceptance authority.

---

*Change scope: documentation only. This ADR does not modify runtime code, CI workflows, secrets, credentials, infrastructure, devices or the `main` branch.*
