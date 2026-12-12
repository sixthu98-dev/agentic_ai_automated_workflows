# ADR: Additive Model Provider Authorization Boundary

## Decision
Adopt an additive authorization boundary, task-aware IPL policy and cross-cutting metadata-only observability. Preserve the Run #58 public method signatures while reconstructing missing modules on the current-main feature branch.

## Invariants
- IPL remains the decision authority; telemetry is not authority.
- The Stateful Orchestrator coordinates execution lifecycle.
- Model provider execution requires a scoped IPL authorization capability.
- Tool Governance Gateway continues to govern external tool operations; this ADR does not replace it.
- A successful HTTP/provider transport does not imply a successful business operation.
- No production activation is authorized by this ADR.

## Compatibility
The reconstructed public contracts retain:
- `ModelAccessPolicy.evaluate(provider, model, task_type)`
- `ModelRouter.complete(provider, model, messages, max_tokens=2048, task_type="chat_completion")`
- `PerplexityOrchestratorProvider.complete(model, messages, max_tokens=2048)`

Direct provider adapter invocation is intentionally no longer permitted. Callers must use the IPL-authorized ModelRouter.

## Limitations
The initial issuer is in-process and uses a scoped capability marker. Production requires verified workload identity, externally protected evidence issuance, policy distribution/version management, and an isolated runtime boundary. No claim of production-grade isolation is made.
