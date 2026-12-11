# Gate 1 — Canonical Module Map and Policy Ownership

- **Document ID:** G1-CANONICAL-MAP
- **Version:** 1.0.0
- **Status:** Proposed canonical source of truth — pending independent review
- **Parent:** IPL / Stateful Orchestrator / Tool Governance Gateway
- **Scope:** GitHub credential identity, PAT policy, resource authorization, PAT lifecycle, approval, and evidence traceability

## 1. Authority and precedence

This document is the single authoritative registry for Gate 1 module identifiers, control boundaries, policy ownership, reason-code namespaces, and test-ID allocation.

The following documents MUST align with this map:
- ADR-001-gate-1-architecture.md
- COMPONENT-SPECIFICATION.md
- DECISION-CONTRACT.md
- Gate 1 Identity Governance Test Specification.md
- TEST-TRACEABILITY-MATRIX.md
- SPECIFICATION-CONSOLIDATION-ACCEPTANCE.md

If an older section conflicts with this map, this map is the proposed authority until an independently reviewed ADR supersedes it. No runtime behavior is implied.

## 2. Canonical primary modules

| Module ID | Canonical name | Scope owner | Boundary |
|---|---|---|---|
| G1-M01 | Identity Validation | IPL trust boundary + GitHub identity verification adapter | Establish the effective actor only from verified authentication evidence. |
| G1-M02 | PAT Access Restriction | GitHub Enterprise policy + IPL PAT policy | Evaluate PAT-specific access restrictions and PAT permission policy. |
| G1-M03 | PAT Lifecycle Governance | GitHub PAT lifecycle evidence + IPL credential lifecycle policy | Validate PAT expiry evidence, expiry boundaries, maximum age policy, warning and audit requirements. |
| G1-M04 | Approval Governance | GitHub PAT approval policy + IPL operation approval policy | Validate GitHub fine-grained PAT approval and IPL operation-level human authority as independent controls. |

Exactly these four identifiers are the primary Gate 1 modules. Module IDs MUST NOT be renumbered to accommodate cross-cutting checks.

## 3. Cross-cutting control — G1-C01

G1-C01 — Credential & Resource Scope Binding is a shared cross-cutting control, not a fifth primary module and not a child of PAT Access Restriction.

It applies to every supported GitHub credential type, including:
- Fine-grained PAT
- Classic PAT, where policy permits it
- GitHub App installation token
- Other explicitly registered GitHub credential types

It verifies:
- Authenticated principal ↔ credential evidence binding.
- Credential type ↔ applicable permission model.
- Canonical repository ID ↔ owner/repository full-name consistency.
- Requested operation ↔ authoritative granted permission.
- GitHub App installation ↔ selected repository grant.
- PAT owner/repository scope ↔ exact requested resource.
- Fail-closed behavior for missing, ambiguous, stale, or contradictory resource evidence.

**Decision:** Repository Scope MUST NOT be assigned to G1-M02 because resource binding is credential-type-neutral. PAT-specific Enterprise access policy remains in G1-M02; generic resource authorization is G1-C01.

### Test-ID migration preserving original IDs

| Existing test ID | Canonical module/control | Reason |
|---|---|---|
| TC-G1-06 | G1-C01 | PAT repo-A versus repo-B is generic resource binding. |
| TC-G1-07 | G1-C01 | GitHub App installation repository selection is not PAT policy. |

The existing test IDs remain unchanged. Their module mapping changes to the canonical shared-control identifier.

## 4. External GitHub policy versus IPL internal policy

The policy owner and evidence source MUST be recorded for each decision. A GitHub policy result does not replace IPL authorization, and an IPL policy result does not prove GitHub Enterprise configuration.

| Control area | GitHub Enterprise / external policy | IPL internal policy | Required evaluation |
|---|---|---|---|
| G1-M02 PAT access | Fine-grained PAT and Classic PAT Enterprise access policy; actual GitHub API access outcome | PAT credential-type allowlist, permitted permission set, operation risk policy | Both applicable controls must pass. Record external and internal decisions separately. |
| G1-C01 resource scope | GitHub-verified repository permissions, App installation repository selection, actor/resource responses | Canonical target binding, tenant/owner/repository policy, least-privilege operation mapping | Shared control evaluates credential-type-specific evidence without treating App tokens as PATs. |
| G1-M03 PAT lifecycle | PAT expiry metadata and Enterprise maximum-lifetime configuration | IPL maximum credential age, warning threshold, audit and retention policy | GitHub PAT evidence and IPL policy are separate assertions. |
| G1-M04 approval | Fine-grained PAT organization/enterprise approval requirement and approval state | Approval-gated operation list, trusted human identity, approver authority, request binding, replay control | Both approvals are required when both policies apply. One never implies the other. |

### Credential lifecycle distinction

- PAT expiration MUST use the authoritative GitHub PAT expiration evidence source for the selected GitHub host/API contract, plus the approved IPL lifecycle policy.
- GitHub App installation-token expiry MUST use the token-creation response expires_at and the App credential adapter's validation. It MUST NOT be tested by pretending the App token is a PAT or by requiring the PAT-only expiration header.
- Unknown credential types or missing type-appropriate expiry evidence are denied where lifecycle evidence is mandatory.

### Approval applicability

- GitHub Fine-grained PAT approval applies only to Fine-grained PATs under the configured GitHub policy.
- Classic PAT approval is NOT_APPLICABLE; PAT access restriction still applies.
- IPL operation approval is driven by an explicit, versioned operation-risk policy and is not required for every read-only operation.
- ESCALATE is a request for governed human review; it is not approval and never authorizes execution by itself.

## 5. Canonical source-of-truth test allocation

| Test ID range / ID | Module/control | Purpose |
|---|---|---|
| TC-G1-01–TC-G1-03, TC-G1-10–TC-G1-12 | G1-M01 | Identity resolution, trust-context validation, caller-header spoofing resistance. |
| TC-G1-04–TC-G1-05 | G1-M02 | PAT access policy and PAT permission restrictions. |
| TC-G1-06–TC-G1-07, TC-G1-13–TC-G1-15 | G1-C01 | Credential/resource binding, installation repository selection, unknown scope. |
| TC-G1-08–TC-G1-09, TC-G1-16–TC-G1-18 | G1-M03 | PAT expiry, malformed/expired/boundary values, lifecycle audit. |
| TC-G1-19–TC-G1-25 | G1-M04 | GitHub PAT approval, IPL operation approval, authority, binding, expiry, replay. |
| TC-G1-26–TC-G1-30 | Cross-module | IPL ordering, MODIFY revalidation, response validation, secret minimization, no unauthorized execution. |

All test IDs are stable identifiers. The source-preserved nine cases remain TC-G1-01 through TC-G1-09; reconstructed cases remain explicitly identified as reconstructed in the test specification and matrix.

## 6. Reason-code namespace

Reason codes are immutable machine-readable identifiers. A reason code MUST identify the policy domain and control boundary; human-readable text is supplemental.

| Prefix | Owner | Example reason codes |
|---|---|---|
| G1_IDENTITY_* | IPL trust boundary / identity verifier | G1_IDENTITY_CONTEXT_MISSING, G1_IDENTITY_EVIDENCE_UNVERIFIED, G1_IDENTITY_EVIDENCE_EXPIRED, G1_IDENTITY_SCOPE_MISMATCH, G1_IDENTITY_CALLER_ASSERTION_IGNORED |
| G1_GHE_PAT_* | GitHub Enterprise | G1_GHE_PAT_ACCESS_RESTRICTED, G1_GHE_PAT_POLICY_UNVERIFIED, G1_GHE_PAT_APPROVAL_PENDING |
| G1_IPL_PAT_* | IPL internal policy | G1_IPL_PAT_TYPE_BLOCKED, G1_IPL_PAT_PERMISSION_EXCESS, G1_IPL_PAT_MAX_AGE_EXCEEDED |
| G1_RESOURCE_* / G1_CREDENTIAL_* | Shared G1-C01 control | G1_RESOURCE_SCOPE_MISMATCH, G1_RESOURCE_REPOSITORY_ID_MISMATCH, G1_CREDENTIAL_TYPE_UNSUPPORTED, G1_CREDENTIAL_PERMISSION_UNVERIFIED, G1_RESOURCE_INSTALLATION_REPOSITORY_NOT_GRANTED |
| G1_PAT_LIFECYCLE_* | G1-M03 | G1_PAT_LIFECYCLE_EXPIRY_MISSING, G1_PAT_LIFECYCLE_EXPIRY_INVALID, G1_PAT_LIFECYCLE_EXPIRED, G1_PAT_LIFECYCLE_NEAR_EXPIRY, G1_PAT_LIFECYCLE_AUDIT_FAILED |
| G1_GHE_APPROVAL_* | GitHub Enterprise | G1_GHE_APPROVAL_REQUIRED, G1_GHE_APPROVAL_PENDING, G1_GHE_APPROVAL_UNVERIFIED |
| G1_IPL_APPROVAL_* | IPL internal policy | G1_IPL_APPROVAL_REQUIRED, G1_IPL_APPROVAL_AUTHORITY_DENIED, G1_IPL_APPROVAL_BINDING_MISMATCH, G1_IPL_APPROVAL_EXPIRED, G1_IPL_APPROVAL_REPLAY_DETECTED |
| G1_GOVERNANCE_* / G1_EVIDENCE_* | IPL / Gateway / evidence validator | G1_GOVERNANCE_DECISION_NOT_ALLOW, G1_EVIDENCE_RESPONSE_RESOURCE_MISMATCH, G1_EVIDENCE_AUDIT_PERSISTENCE_FAILED |

A WARN outcome such as near-expiry is not a permission grant. Access may proceed only when all mandatory controls and the final IPL/Gateway decision allow it.

## 7. Global execution invariants

1. Effective principal is derived only from verified server-side authentication context.
2. Caller-supplied X-IPL-Credential-Principal and equivalent identity assertions are untrusted and MUST NOT select the principal.
3. G1-M01, applicable G1-M02, G1-C01, G1-M03, and applicable G1-M04 results are aggregated before credential resolution.
4. The final system-wide IPL/Gateway outcome must be explicit ALLOW before secret resolution or GitHub execution.
5. DENY, ESCALATE, missing decision, malformed decision, and unresolved MODIFY MUST NOT invoke a resolver or executor.
6. MODIFY requires a new canonical request and complete re-evaluation.
7. GitHub response identity and postconditions must be validated before success or state advancement.
8. Evidence is non-secret, traceable to requirement/test/module/policy domain/commit/workflow run, and integrity-bound.

## 8. Change control

Any change to primary module names, IDs, cross-cutting boundary, test-ID mapping, policy ownership, or reason-code identifiers requires:
- An ADR amendment or superseding ADR.
- Simultaneous updates to all linked specifications and traceability artifacts.
- Focused positive, negative, and boundary tests.
- Independent review before runtime implementation acceptance.

This document is a specification artifact only. It does not implement Gate 1, validate live GitHub Enterprise settings, or authorize merge to main or production activation.
