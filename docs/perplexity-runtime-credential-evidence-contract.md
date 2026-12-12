# Perplexity Runtime Credential Verification — Evidence Contract

**Contract version:** 1.0.0  
**Verification state at publication:** PENDING  
**Applies to:** Perplexity Orchestrator using the OpenAI Python SDK-compatible endpoint  
**Execution boundary:** A separately authorized runtime environment only

## 1. Purpose and assurance boundary

This contract defines the evidence required to move runtime credential verification from `PENDING` to a factual result. It is deliberately separate from the existing SDK HTTP mock test.

The following claims are independent:

| Claim | Current classification | What can establish it |
|---|---|---|
| Actual SDK integration path | `VERIFIED_THROUGH_HTTP_MOCK` | CI test using the real SDK and an in-process HTTPX2 MockTransport |
| Runtime credential resolution | `PENDING` | Authorized runtime confirms that a secret reference resolves without disclosing its value |
| Runtime credential authentication | `PENDING` | A bounded request to the intended provider succeeds using the runtime-resolved credential |
| Live provider connectivity | `NOT_VERIFIED` | Successful network/TLS/provider response from the authorized runtime |
| Production runtime acceptance | `NOT_APPROVED` | Separate independent acceptance against the applicable production controls |

A mock response, SDK construction test, environment-variable name, secret reference, or successful CI run MUST NOT be represented as proof of live authentication or connectivity.

## 2. Authorized execution boundary

A credential verification run MUST:

1. Execute only in a designated runtime environment whose owner has explicitly authorized the test.
2. Obtain the credential through that environment's approved secret manager or workload identity integration.
3. Use a least-privilege credential scoped to the intended provider/account and required model access.
4. Keep the credential value in process memory only; never write it to source, repository files, command-line arguments, workflow outputs, logs, traces, test reports, screenshots, or evidence artifacts.
5. Avoid transmitting the credential to any endpoint other than the configured provider endpoint.
6. Use a bounded, non-sensitive probe request with a low token ceiling and an explicit timeout.
7. Pass through the IPL policy and Orchestrator/Tool Governance Gateway decision boundary before provider dispatch.
8. Record the outcome and safe metadata only. A failed or ambiguous request MUST remain failed/unknown; it MUST NOT be retried in an uncontrolled loop.

CI and HTTP-mock jobs MUST NOT receive production credentials and MUST NOT perform live provider calls.

## 3. Required evidence record

The machine-readable record is defined by `schemas/perplexity-runtime-credential-evidence.schema.json`. Start from `evidence/perplexity-runtime-credential-verification.template.json`.

Required evidence dimensions:

- **Identity and provenance:** schema/contract version, verification ID, timestamp, repository, source commit SHA, runtime environment identifier, deployment/workload identity reference, operator/authorizer reference, and run/trace identifier.
- **Credential custody:** secret-manager type, opaque secret reference, secret version identifier, and resolution outcome. Do not include the credential, an authorization header, or a reusable credential fingerprint.
- **Target binding:** provider, configured base URL, requested model, and the approved account/project or tenant scope reference.
- **Execution controls:** IPL decision, gateway decision, probe type, request timeout, maximum output tokens, and whether the call was actually sent to the live provider.
- **Provider result:** transport/connectivity result, authentication result, HTTP status when available, provider request ID when safe, response-contract validation, and sanitized error category.
- **Evidence integrity:** source SHA, runtime run ID, artifact references, artifact SHA-256 values, and evidence producer identity.
- **Explicit dispositions:** credential verification, live connectivity, and production acceptance statuses.

The record MUST NOT contain prompts with sensitive data, provider response content, secrets, personal data, raw environment dumps, or unrestricted request/response headers.

## 4. Status semantics

### Credential resolution
- `PENDING`: no authorized runtime result.
- `PASS`: secret manager resolved the referenced secret for the expected workload identity; value was not disclosed.
- `FAIL`: resolution was denied, missing, expired, or otherwise unsuccessful.
- `INCONCLUSIVE`: evidence was incomplete or could not be correlated.

### Authentication and connectivity
- `NOT_RUN`: no live request was attempted.
- `PASS`: the authorized runtime received a successful provider response and the response contract passed.
- `FAIL`: provider authentication, transport, or response validation failed.
- `INCONCLUSIVE`: timeout, ambiguous network outcome, uncorrelated response, or insufficient evidence.

A successful response establishes only the tested credential/endpoint/model/runtime combination at the recorded time. It does not prove credential lifecycle governance, revocation enforcement, organization-wide permissions, or future availability.

### Production acceptance
Production acceptance MUST remain `NOT_APPROVED` until a separate independent review validates runtime identity, secret custody, scope, IPL enforcement, gateway enforcement, audit integrity, deployment provenance, failure/recovery behavior, and operational controls. A successful credential probe alone cannot authorize production activation.

## 5. Evidence collection and validation

The authorized runtime owner should:

1. Confirm the target environment, workload identity, provider endpoint, model, scope, and change window.
2. Approve the exact probe and its cost/request limits.
3. Resolve the secret through the approved secret manager without printing or exporting it.
4. Record the IPL and gateway decisions before dispatch.
5. Send one bounded live request through the production-intended SDK path.
6. Validate the HTTP/provider result and expected response structure.
7. Correlate runtime logs and provider request ID using the verification ID/trace ID, with secret and content redaction.
8. Populate the evidence record, validate it against the JSON Schema, and attach integrity-checked evidence artifacts.
9. Have an independent reviewer verify provenance and status transitions.

Do not repeat a request after an ambiguous timeout until the provider's request outcome is reconciled. A retry can create additional usage or cost.

## 6. Acceptance matrix

| Condition | Credential verification | Live connectivity | Production acceptance |
|---|---|---|---|
| HTTP mock only | PENDING | NOT_VERIFIED | NOT_APPROVED |
| Secret resolved, no provider call | PASS (resolution only) | NOT_VERIFIED | NOT_APPROVED |
| Live request succeeds and evidence validates | PASS | VERIFIED | NOT_APPROVED pending independent review |
| Authentication rejected | FAIL | VERIFIED (provider reachable; authentication failed) | NOT_APPROVED |
| Timeout or uncorrelated result | INCONCLUSIVE | INCONCLUSIVE | NOT_APPROVED |
| Independent production controls accepted | PASS, if still current | VERIFIED, if still current | APPROVED only by authorized acceptance authority |

## 7. Change-control invariants

- Evidence is immutable once submitted; corrections create a superseding record with a reference to the prior verification ID.
- Every result is bound to an exact 40-character source commit SHA and a specific runtime deployment/workload identity.
- A credential rotation, scope change, endpoint change, model change, deployment change, or material policy change invalidates the applicability of prior evidence and requires reassessment.
- Missing evidence is not a pass. Unknown is not permission.
- This contract and its pending template are specifications, not proof that a runtime credential exists or has been tested.
