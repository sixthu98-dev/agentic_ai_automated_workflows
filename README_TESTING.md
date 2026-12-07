# Quality assurance and integration test contracts

The repository includes a transport-neutral message processor plus a governed
application-service/tool-execution path. Production-specific wire schemas,
service endpoints, telemetry backends, database engines and production SLOs
remain owner-supplied integration inputs; local adapters below are runnable
reference implementations, not production credentials or live integrations.

## Application processing path

application.runtime.GovernedMessageProcessor validates each message envelope
before invoking its handler. Invalid messages are rejected without handler
execution. Handler exceptions become explicit failed outcomes. Every input is
represented in batch counters, and the resulting metrics are evaluated against
a caller-supplied SLO policy.

## Governed application service and tool boundary

application.service.GovernedApplicationService delegates tool requests to
application.tool_gateway.ToolGovernanceGateway. The gateway applies the
injected authorization policy before invoking the injected tool executor. It
supports ALLOW, DENY, MODIFY and ESCALATE; only ALLOW and a policy-supplied
MODIFY argument map can proceed. Required audit events must persist before
execution, and result/audit validation occurs before success is returned.

application.adapters.tool_registry provides an explicit local callable
registry and allowlist policy. It does not dynamically import or execute
unregistered tools. application.adapters.sqlite_event_store provides an
append-only SQLite development/test store with tenant-scoped reads.
application.adapters.telemetry.LoggingTelemetrySink emits event metadata only
and deliberately excludes tool arguments and result bodies.

These adapters demonstrate the ports and failure semantics. They do not claim
to connect an actual production database, OTLP/Prometheus endpoint, production
application service, or external MCP/API tool. Replace the adapters only after
the owner supplies the authoritative schema, service contract, DB topology and
telemetry/exporter configuration.

## Protocol message envelope

validate_protocol_message requires non-empty string values for message_id,
message_type, source and trace_id, plus a mapping-valued payload. Unknown keys
are accepted as extension fields. The contract is intentionally minimal and
must be reconciled with the authoritative domain wire schema before production
integration.

## Evaluation batch SLO

evaluate_batch_slo checks non-empty batches, valid/non-negative counters,
total == succeeded + failed, a configured minimum success rate and a configured
maximum duration in milliseconds. Thresholds are mandatory inputs; no
production SLO value is assumed. Equality at either threshold passes. Malformed
or inconsistent observations fail closed.

## System-wide evaluation

quality_assurance.system_evaluation.evaluate_system_execution independently
reconciles outcomes with counters, verifies protocol rejection evidence and
trace correlation for accepted messages, and recomputes the SLO result rather
than trusting the result stored by the processor. An end-to-end system test now
connects protocol validation, the application service, tool authorization,
SQLite audit persistence and system evaluation.

## Test layers

- protocol_message_contract: protocol envelope unit tests.
- eval_batch_slo: SLO calculator unit tests.
- tool_execution_contract: tool gateway unit tests for allow/deny/modify/escalate.
- application_integration: application service, tool registry, persistence and telemetry integration.
- execution_adapter_contract: persistence/tool adapter port conformance.
- fault_injection: audit-store, executor and telemetry failure-path tests.
- system_wide_evaluation: cross-layer outcome, counter, trace, audit and SLO checks.
- junit_evidence: the complete pytest suite and non-empty JUnit evidence.

## Run tests

    python -m pip install pytest
    python -m pytest -q
    python -m pytest -q -m protocol_message_contract
    python -m pytest -q -m eval_batch_slo
    python -m pytest -q -m tool_execution_contract
    python -m pytest -q -m application_integration
    python -m pytest -q -m execution_adapter_contract
    python -m pytest -q -m fault_injection
    python -m pytest -q -m system_wide_evaluation
