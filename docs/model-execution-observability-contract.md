# Model Execution Governance & Observability Contract

Status: Feature-branch implementation; production activation not authorized.

## Baselines
- Implementation base: current `main` at `cf3609981d42e21d88d3f41d1e263d4962334555`.
- Compatibility reference: Run #58 source at `106ca9be5b3e756c69de97236c4a4fe1b1e37826`.
- The Run #58 source commit is a reference only; it is not merged into this branch.

## Control sequence
1. IPL legacy route policy evaluates provider/model.
2. Task-aware IPL policy V2 evaluates provider/model/task_type; unknown tasks deny.
3. Orchestrator resolves the registered provider only after both ALLOW decisions.
4. IPL issues short-lived, request-digest- and policy-version-bound authorization evidence.
5. AuthorizedProviderBoundary scopes the evidence to one provider call.
6. Adapter-side guard rejects direct invocation without matching evidence.
7. Provider response is validated before application content is returned.
8. Metadata-only telemetry records transport success separately from business-operation success.

## Authorization evidence
Evidence binds subject, provider, model, task type, canonical request SHA-256, policy version, issue time and expiry. The in-process issuer is a prototype capability boundary. It does not independently prove workload identity and is not a production security boundary against hostile code in the same Python process.

## Response validation
The adapter rejects missing response objects, malformed/empty choices, missing content, non-string content, provider error/incomplete status, incomplete finish reasons and configured output-limit violations. Application result is returned only after validation.

## Telemetry
Events contain provider, model, task type, elapsed milliseconds, transport_success, operation_success and sanitized error type. Prompts, response bodies, credentials and exception messages are excluded. Telemetry sink failures do not alter governance decisions.

## Negative verification
The focused adapter suite covers direct bypass, missing/expired/mismatched evidence, task-type denial, IPL DENY/ESCALATE, unknown provider, provider timeout, malformed/incomplete response and transport/business outcome separation.

## Release gates
- M1 Model Execution Contract: schema and request validation tests.
- M2 Task-Type Policy V2: unknown task denied.
- M3 Authorized Provider Boundary: direct adapter bypass denied. Production provider execution remains unapproved until this gate is independently verified.
- M4 Observability Adapter: telemetry assertions pass; telemetry is not authorization proof.
- M5 Response Validator: malformed/incomplete response tests pass.
- M6 CI Integration: focused tests and full regression evidence bound to the branch commit.
