# ARAS Native Runtime Adapter Conformance

**Version:** 1.0.1  
**Status:** Native six-scenario CI acceptance verified for source SHA 07e6c02048c4c6f550b11dc815a43dd29a43c8f5  
**PR:** #44 — merged  
**Workflow run:** 49375315968

## 1. Purpose

ARAS defines a provider-neutral RuntimeAdapter boundary with native framework
drivers for LangGraph, OpenAI Agents SDK, and Google ADK. SDKs own native
workflow mechanics; they do not own enterprise identity, IPL governance,
canonical state, evidence lifecycle, or external side-effect authorization.

## 2. Execution boundary

Application Request → IPL policy/context/risk decision → Stateful Orchestrator
→ RuntimeAdapter → Native Framework Driver → GovernedToolBridge
→ Tool Governance Gateway → Effect Service / Outbox → StateRepository and Audit/Evidence.

No framework callback receives the effect store or an unmanaged connector.
Framework tool functions call GovernedToolBridge, which validates trusted tenant
and run identifiers captured from the application request before dispatching
through the adapter Gateway. Gateway DENY, malformed decisions, and Gateway
outages do not execute effects.

Native framework approval and IPL/Gateway authorization are separate controls.
Human approval is not a substitute for Gateway authorization.

## 3. Native driver mappings

| Framework | Native runtime objects | Approval pause/resume | Recovery |
|---|---|---|---|
| LangGraph | StateGraph + compiled graph | interrupt() / Command(resume=...) | Checkpointer and tenant-qualified thread_id; CI uses AsyncPostgresSaver |
| OpenAI Agents SDK | Agent + Runner + function_tool | needs_approval=True, RunState approve/reject | RunState.to_json()/from_json() inside a trusted application checkpoint |
| Google ADK | LlmAgent + Runner + FunctionTool | require_confirmation=True; resume same invocation | DatabaseSessionService and resumable App session/invocation |

Tests use deterministic models implementing each SDK's actual model interface.
They do not make external model API calls or mock the framework runner.

## 4. Native conformance result

The uploaded JUnit reports and aggregate JSON for the pinned run record:

| Runtime | Version | Executed | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|---:|
| LangGraph | 1.3.3 | 6 | 6 | 0 | 0 | 0 |
| OpenAI Agents SDK | 0.27.0 | 6 | 6 | 0 | 0 | 0 |
| Google ADK | 2.16.1 | 6 | 6 | 0 | 0 | 0 |
| **Total** | — | **18** | **18** | **0** | **0** | **0** |

Aggregate report: overall_status=PASS, acceptance_met=true,
production_approval=NOT_GRANTED. The report binds the result to source SHA
07e6c02048c4c6f550b11dc815a43dd29a43c8f5 and Python 3.12.16.

Local provider-neutral reference-suite results and CI native SDK results are
different evidence scopes. Local SDK package unavailability does not negate
the successful native CI execution recorded above.

## 5. Acceptance boundary

The six native scenarios are tenant isolation, unauthorized tool-call rejection,
workflow interruption/resume, driver-restart recovery, concurrent idempotency,
and audit completeness/integrity.

This result establishes native six-scenario conformance for the cited source SHA
and workflow run. It does not establish M1/M2 harness acceptance, production
StateRepository assurance, production IPL-integrated Gateway deployment,
outbox/inbox uncertain-outcome reconciliation, signed/encrypted checkpoints,
sandbox/egress assurance, or independent release attestation.

See aras-m1-m2-integration-status.md for the separate M1/M2 gate matrix.
production_approval remains NOT_GRANTED. No production deployment or
production authorization is implied.
