# M3 Multi-Platform Workload Identity and Isolated Runtime Architecture

**Status:** Architecture baseline / implementation pending  
**Applies to:** PR #17 — authorized model execution boundary and observability  
**Production authorization:** NOT GRANTED  
**Policy:** Fail closed

## 1. Purpose and scope

This document establishes one M3 production-security architecture that supports workloads operating across:

1. Kubernetes with SPIFFE/SPIRE.
2. AWS IAM with OIDC federation and AWS STS.
3. Azure Managed Identity, with Microsoft Entra Workload ID federation for Kubernetes pods.
4. Google Cloud Workload Identity Federation (WIF).
5. A separately controlled, isolated provider-execution runtime owned by an authorized Runtime Owner.

These are supported deployment and identity-integration targets, not five interchangeable identity assertions that a single request may choose at runtime. Each deployed workload must have an explicitly registered authoritative identity source and trust configuration. Cross-cloud federation is allowed only through an explicitly configured trust relationship. There is no automatic fallback between identity providers, tenants, audiences, or environments.

The Runtime Owner-controlled isolated runtime is a mandatory enforcement boundary across the supported cloud identity options. It is not an optional fifth authentication mechanism.

This is an architecture and contract document. It does not create cloud resources, configure trust relationships, provision credentials, operate a runtime, or authorize production provider calls.

## 2. Security and architecture invariants

- **IPL remains the system-wide intelligence and governance authority.** It evaluates goals, policy, identity context, request scope, risk, and the model-execution decision. It is not an Agent or a provider adapter.
- **The Stateful Orchestrator owns execution lifecycle and sequencing.** It obtains authorization before dispatching to the external provider boundary.
- **Model Provider Authorization Boundary and Tool Governance Gateway are distinct.** Model inference calls pass through the model authorization boundary; MCP/API/tool operations pass through the Tool Governance Gateway.
- **Authentication is not authorization.** A valid workload identity proves which workload is calling. It does not, by itself, authorize a provider, model, task, tenant, or request.
- **Authorization evidence is not runtime isolation.** A signed grant does not replace enforcement inside the separately controlled runtime.
- **Database is the persistence substrate.** Persist identity-verification metadata, authorization evidence references, replay/idempotency records, run state, and audit events; do not treat the database as the source of identity or policy authority.
- **Unknown, missing, expired, unverifiable, stale, or mismatched evidence means DENY.**
- **Credential resolution occurs only after identity verification, IPL ALLOW, signed-evidence verification, and runtime enforcement checks.**
- **Production authorization is a separate acceptance state from CI/test success and telemetry success.**

## 3. Target architecture

```text
Workload / Application
        |
        v
Platform Identity Adapter
  | Kubernetes: SPIFFE/SPIRE
  | AWS: IAM OIDC -> STS
  | Azure: Managed Identity / Entra Workload ID
  | GCP: Workload Identity Federation
        |
        v
VerifiedWorkloadIdentity
        |
        v
IPL Decision Engine <---- Policy / Tenant / Scope / Risk
        |
        | ALLOW only
        v
External Authorization Evidence Issuer
  | canonical request-bound claims
  | protected signing key (KMS/HSM or equivalent)
        |
        v
Stateful Orchestrator
        |
        v
Runtime Owner-controlled Isolated Execution Boundary
  | re-verify workload identity and signed grant
  | enforce tenant / environment / provider / model / task
  | atomically consume jti and enforce idempotency
  | resolve provider credential after all checks
        |
        v
Provider Adapter -> External Model Provider
        |
        v
Response Validator -> Sanitized Telemetry / Audit / State
```

The runtime ingress and provider adapter boundary both enforce authorization. An in-process Python object, context variable, private seal, module guard, or test mock is not a production security boundary.

## 4. Platform identity adapters

All adapters implement the same logical contract and return a normalized identity object. Platform-specific tokens and credentials must not be copied into application logs or audit payloads.

| Platform | Workload identity source | Required validation | Important boundary |
|---|---|---|---|
| Kubernetes / SPIFFE-SPIRE | SPIRE-issued SVID obtained through the SPIFFE Workload API; workload attestation and registration selectors | Trust domain, SPIFFE ID, SVID validity, expected workload selectors, audience where JWT-SVID is used, trust bundle and rotation | Prefer X.509-SVID/mTLS for workload-to-workload authentication where supported. Use JWT-SVID only for a federation flow that requires it, with strict audience and short validity. |
| AWS IAM / OIDC | OIDC subject token exchanged through AWS STS `AssumeRoleWithWebIdentity` | Exact provider/issuer, audience, subject, trust policy conditions, role scope, session duration and account | Use narrowly scoped roles and exact `aud`/`sub` trust conditions. Do not accept arbitrary role ARNs or caller-supplied claims. |
| Azure | Azure Managed Identity on supported Azure compute; Microsoft Entra Workload ID and federated identity credentials for Kubernetes pod workloads | Managed identity resource/client identity or exact federated issuer, subject and audience; tenant and resource scope | A cluster/control-plane managed identity is not automatically the pod's workload identity. For AKS pods, use the documented Entra Workload ID federation path rather than treating a node identity as a pod identity. |
| Google Cloud | Workload Identity Federation using a configured workload identity pool/provider; GKE Workload Identity Federation for GKE workloads | Provider issuer, subject/token attributes, audience, attribute mapping and conditions; target service-account/resource permissions | Prefer short-lived federation over service-account key files. Grant only the resource permissions needed by the workload. |

### 4.1 Kubernetes with SPIFFE/SPIRE

Use SPIRE Server/Agent and the SPIFFE Workload API to attest the workload and issue short-lived SVIDs. Bind registration entries to controlled selectors such as cluster, namespace, service account, and workload identity. Validate the trust domain and identity against a centrally managed allowlist.

Prefer X.509-SVID and mutually authenticated TLS for service-to-service calls where the consuming service supports it. If JWT-SVID is needed for an external federation exchange, constrain the issuer, subject and audience, validate signature and time claims, and avoid treating a bearer JWT as replay-proof.

### 4.2 AWS IAM and OIDC federation

Use an explicitly registered OIDC identity provider and a dedicated IAM role for each bounded workload or execution domain. The role trust policy must pin the expected issuer, audience, and subject. The runtime must not accept a caller-provided role ARN as authorization.

Use AWS STS to obtain short-lived role credentials only after the federated assertion is validated by the trust policy. Apply least-privilege IAM permissions and short session durations. Where supported and deliberately configured, additional IdP-supplied role/session controls may further constrain role assumption; their absence must not weaken the base issuer/audience/subject checks.

### 4.3 Azure Managed Identity and Entra Workload ID

Use Managed Identity for workloads executing on Azure compute where the identity is assigned to that resource. For Kubernetes pod-to-Azure access, use Microsoft Entra Workload ID: the cluster OIDC issuer and a projected Kubernetes service-account token are bound through a federated identity credential to a managed identity or application.

The verifier must distinguish cluster identity, node/kubelet identity, and pod workload identity. Bind each execution workload to its intended tenant, federated issuer, namespace/service-account subject, audience, and least-privilege Azure resource role. Do not infer pod identity from the AKS control-plane identity.

### 4.4 Google Cloud Workload Identity Federation

Configure a workload identity pool and provider for each approved external trust domain. Validate the issuer and audience, map only required token attributes, and use restrictive attribute conditions to bind the expected tenant, subject, repository/environment or Kubernetes workload attributes as applicable.

Grant the federated principal access only to required Google Cloud resources. If service-account impersonation is used, constrain the principal and impersonation permission; do not distribute long-lived service-account key files to workloads.

## 5. Normalized identity contract

A platform adapter returns a verified identity value with at least:

```json
{
  "identity_provider": "spiffe|aws-oidc|azure-managed-identity|gcp-wif",
  "issuer": "trusted-issuer-identifier",
  "subject": "canonical-workload-subject",
  "audience": "configured-audience",
  "tenant_id": "tenant-identifier",
  "environment": "registered-environment",
  "workload_id": "canonical-workload-id",
  "resource_scope": ["registered-resource-scope"],
  "authentication_method": "platform-specific-method",
  "issued_at": "RFC3339 timestamp",
  "expires_at": "RFC3339 timestamp",
  "verification_profile": "versioned-trust-profile",
  "source_token_digest": "sha256:..."
}
```

This is a normalized internal contract, not a replacement token and not a portable cloud credential. Keep raw access tokens, private keys, session credentials, and bearer assertions out of this object and out of durable logs. Persist only the minimum sanitized metadata needed for audit.

Each trust profile must be versioned and bind an exact identity provider, issuer, audience, tenant, environment, subject pattern or allowlist, and permitted resource scope. Wildcard subjects are prohibited unless a separately reviewed policy defines a narrow, testable pattern.

## 6. External signed authorization evidence (M3.2)

Identity verification and authorization evidence issuance are separate operations.

After a verified identity is presented to IPL and the applicable policy returns ALLOW, an independently operated Authorization Evidence Issuer creates a short-lived signed grant. The issuer must be outside the provider process and protected by an independently controlled workload identity and signing key held in KMS, HSM, or an equivalent protected signing service.

The canonical signed claims must bind at least:

- issuer, key identifier and approved signing algorithm;
- verified workload issuer, subject, tenant, environment and audience;
- provider, model and task type;
- canonical request digest;
- policy identifier and policy version;
- permitted operation/resource scope;
- decision, issued-at, not-before and expiry;
- unique authorization identifier (`jti`).

Canonicalize the signed payload using the agreed canonical JSON profile (RFC 8785 where adopted). Pin accepted algorithms and trusted key identifiers in verifier configuration; reject unsigned tokens, algorithm substitution, unknown keys, malformed claims, and caller-minted evidence. The verifier must check every request-bound claim against the live execution request and the currently accepted policy version.

An ALLOW grant is not a general-purpose bearer authorization. It is valid only for its exact tenant, workload, environment, provider/model/task, request digest, policy version, scope, audience, and validity window.

## 7. Isolated runtime enforcement (M3.3)

The authorized Runtime Owner operates the provider-execution runtime and independently controls its deployment, security configuration, workload identity binding, credential access, and runtime evidence.

Minimum enforcement requirements:

1. Separate the provider runtime security boundary from the application and implementation-authoring environment.
2. Verify platform workload identity and the externally signed authorization grant at ingress.
3. Re-check audience, tenant, environment, subject, scope, provider, model, task, request digest, policy version, validity window, and issuer/key status at the provider execution boundary.
4. Resolve provider credentials through the approved secret/credential service only after all authorization checks pass.
5. Restrict network egress to required policy, identity, replay-store, secret, and provider endpoints.
6. Do not expose provider credentials, raw prompts/responses, signed bearer grants, or secret-bearing exception text in logs, traces, CI artifacts, or telemetry.
7. Deny execution if any verifier, policy authority, issuer, key service, replay store, credential service, or enforcement point is unavailable or returns an ambiguous result.

The Runtime Owner must supply the runtime image digest, isolation configuration, deployment identity, enforcement configuration version, and independent acceptance evidence. A CI runner or a successful unit-test process does not become the production runtime by implication.

## 8. Replay prevention and idempotency (M3.4)

Use a durable, strongly consistent replay/idempotency store controlled by the runtime security boundary.

- Atomically claim each authorization `jti` under a uniqueness key that includes its issuer. Retain the replay marker through evidence expiry plus the approved clock-skew and processing allowance.
- Bind the idempotency record to tenant, verified workload identity, canonical request digest, provider, model, task type, and policy version.
- Reject reuse of a consumed `jti` with changed request content, changed tenant, changed identity, or changed execution scope.
- A retry with the same idempotency key must retrieve the recorded operation state/result; it must not silently initiate a second provider call.
- Handle concurrent submissions with a single atomic winner. Store outage, uncertain commit status, and crash-recovery ambiguity are fail-closed.
- Where the external provider supports idempotency keys, propagate a derived, non-sensitive provider idempotency key. Where it does not, a timeout after dispatch may leave the provider outcome unknown; record `OUTCOME_UNKNOWN` and require reconciliation rather than blindly replaying the request.

The replay store is persistence for enforcement state; it is not the identity authority or IPL policy authority.

## 9. Independent negative security verification (M3.5)

Run independent tests against the actual isolated enforcement boundary and each configured identity integration. Mock-only in-process tests are insufficient.

Required negative cases include:

- missing, expired, not-yet-valid, revoked or malformed platform identity;
- unknown issuer/trust domain, invalid signature, unknown key, wrong audience, tenant, subject, environment or scope;
- forged, tampered, locally minted, expired or wrong-key authorization evidence;
- request digest, provider, model, task, policy version or runtime audience mismatch;
- duplicate `jti`, concurrent replay race, changed-payload idempotency reuse and cross-tenant collision;
- identity provider, issuer, KMS/HSM, policy service, key-discovery, replay-store or credential-service outage;
- provider timeout, ambiguous dispatch result, malformed/incomplete provider response, and secret-bearing exception sanitization.

For every denied case, assert both zero provider invocations and zero provider-credential resolutions. Include positive cases for each approved platform profile and rotation/expiry behavior. Test evidence must identify the exact test target and source/runtime versions.

## 10. Production acceptance evidence (M3.6)

Produce a sanitized, immutable evidence bundle bound to the exact candidate source commit and target environment. Include:

- source commit SHA and repository/ref;
- runtime image digest and isolation profile;
- platform identity provider, trust-profile/configuration version and verifier version;
- authorization issuer version, signing-key identifier (never key material), accepted algorithm and policy ID/version;
- replay/idempotency store implementation/configuration version;
- positive and negative test reports, coverage summary and test-target identity;
- artifact SHA-256 and signed build/runtime attestations where supported;
- independent Runtime Owner and Security Owner acceptance, approver identity, timestamp and gate-by-gate decision.

The implementation author cannot independently self-approve the production runtime. A missing, unverifiable, expired, or rejected artifact leaves the associated gate pending or rejected.

## 11. Release-state contract

The release lifecycle uses exactly five normative states. These states distinguish implementation progress, independent verification, and production acceptance; they are not interchangeable aliases for CI status.

| State | Entry criteria / meaning | Provider execution |
|---|---|---|
| `M3_IMPLEMENTATION_PENDING` | M3.1–M3.5 implementation is incomplete, or implementation evidence has not been assembled for independent review. This is the initial state. | DENY |
| `M3_INDEPENDENT_VERIFICATION_PENDING` | The implementation owner has declared M3.1–M3.5 ready for review and supplied candidate evidence, but independent verification against the actual configured identity integrations, isolated runtime boundary, and durable replay/idempotency controls is incomplete. | DENY |
| `M3_M3_1_TO_M3_5_VERIFIED` | An independent verifier has passed and recorded M3.1–M3.5 for the exact candidate source commit, runtime image/configuration, and target environment. This confirms the technical security gates only; it is not production acceptance. | DENY |
| `M3_6_ACCEPTANCE_PENDING` | M3.1–M3.5 are independently verified, and the immutable M3.6 acceptance bundle is being reviewed or is awaiting the required independent Runtime Owner and Security Owner decisions. | DENY |
| `M3_PRODUCTION_AUTHORIZED` | M3.1–M3.5 are independently verified and M3.6 is independently accepted, with all evidence bound to the exact source commit, runtime image/configuration, and target environment. | Permit only the explicitly accepted scope |

### 11.1 State progression and promotion controls

The expected progression is:

`M3_IMPLEMENTATION_PENDING` → `M3_INDEPENDENT_VERIFICATION_PENDING` → `M3_M3_1_TO_M3_5_VERIFIED` → `M3_6_ACCEPTANCE_PENDING` → `M3_PRODUCTION_AUTHORIZED`.

A state may advance only when its entry criteria are evidenced and independently validated by the authority responsible for that gate. Implementation authors cannot self-certify independent verification or production acceptance. A failed, expired, revoked, mismatched, or unverifiable gate must not advance; it returns the release to a non-authorized state and requires remediation and re-verification. Any change to the bound source commit, runtime image, enforcement configuration, trust profile, policy version, or target environment invalidates the affected evidence and requires the applicable gates to be repeated.

The release decision is fail-closed: missing, unknown, ambiguous, or out-of-sequence state is DENY. A test PASS, CI green check, telemetry success, successful cloud token exchange, valid workload identity, or `M3_M3_1_TO_M3_5_VERIFIED` alone must never promote the release to `M3_PRODUCTION_AUTHORIZED`. Only the final state permits provider production execution, and only within the exact independently accepted scope.

## 12. Implementation sequence

1. **M3.1 — Identity adapter contracts:** define the normalized identity schema, trust-profile registry, and isolated integration tests for SPIFFE/SPIRE, AWS OIDC, Azure Managed Identity/Entra Workload ID, and GCP WIF.
2. **M3.2 — External issuer/verifier:** implement canonical request-bound evidence issuance and verification using externally protected signing keys.
3. **M3.3 — Runtime enforcement:** Runtime Owner provisions and demonstrates the isolated execution boundary and just-in-time credential resolution.
4. **M3.4 — Replay/idempotency:** implement durable atomic claims and ambiguous-outcome handling.
5. **M3.5 — Independent security tests:** run negative and positive tests against each real configured trust integration and the isolated provider boundary.
6. **M3.6 — Acceptance evidence:** Runtime Owner and Security Owner independently verify and sign off on the exact candidate commit/environment.

No provider production execution is enabled by completing this document or merging the architecture alone.

## 13. Official platform references

- SPIFFE concepts and SVID guidance: https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/
- SPIRE architecture, node and workload attestation: https://spiffe.io/docs/latest/spire-about/spire-concepts/
- AWS IAM OIDC/STS condition context: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html
- AWS STS OIDC federation controls (announced 8 December 2026): https://aws.amazon.com/about-aws/whats-new/2026/12/sts-oidc-federation-controls/
- Microsoft Entra Workload ID on AKS: https://learn.microsoft.com/azure/aks/workload-identity-overview
- Azure Managed Identity in AKS: https://learn.microsoft.com/en-us/azure/aks/managed-identity-overview
- Google Cloud Workload Identity Federation: https://docs.cloud.google.com/iam/docs/workload-identity-federation
- Workload Identity Federation with Kubernetes: https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-kubernetes
