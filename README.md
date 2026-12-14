# Agentic AI Automated Workflows

## ARAS — Agent Runtime Architecture Selection

ARAS defines a provider-neutral runtime boundary for enterprise agent execution. Native framework drivers are implemented as adapters; they do not replace IPL governance, the Stateful Orchestrator, Tool Governance Gateway, StateRepository, Evidence Lifecycle, or Persistence boundaries.

### Native runtime candidates

- LangGraph 1.3.3 — stateful graph orchestration, interruption and durable checkpointing.
- OpenAI Agents SDK 0.27.0 — Agent/Runner execution, approval interruptions and serializable RunState.
- Google ADK 2.16.1 — LlmAgent/Runner execution, tool confirmation and persistent sessions.

### Engineering acceptance

All three candidates must pass the same six native conformance scenarios before production consideration:

1. Tenant isolation.
2. Unauthorized tool-call rejection.
3. Workflow interruption and resume.
4. Recovery after driver restart.
5. Idempotency under concurrency.
6. Audit completeness and integrity.

See [ARAS Native Runtime Adapter Conformance](docs/aras-native-runtime-conformance.md). The feature-branch CI job publishes individual JUnit evidence and a consolidated fail-closed JSON report. Missing or skipped native SDK tests are blocked, never accepted. Production approval remains independent and is not granted by this test harness.
