# ARAS Native Runtime Adapter Conformance

**Version:** 1.0.0  
**Status:** Proposed implementation; native SDK execution pending CI installation and verification  
**Branch:** feat/aras-runtime-adapter-conformance-20261215

## 1. Purpose

Implement a provider-neutral ARAS RuntimeAdapter boundary with native framework drivers for LangGraph, OpenAI Agents SDK, and Google ADK. The SDKs own native workflow mechanics; they do not own enterprise identity, IPL governance, canonical state, evidence lifecycle, or external side-effect authorization.

## 2. Execution boundary

Application Request → IPL policy/context/risk decision → Stateful Orchestrator → RuntimeAdapter → Native Framework Driver → GovernedToolBridge → Tool Governance Gateway → Effect Service / Outbox → StateRepository and Audit/Evidence.

No framework callback receives the effect store or an unmanaged connector. Framework tool functions call GovernedToolBridge, which validates the trusted tenant and run identifiers captured from the application request before dispatching through the RuntimeAdapter's Gateway. Gateway DENY, malformed decisions, and Gateway outages do not execute effects.

Native framework approval and IPL/Gateway authorization remain separate controls. Human approval is not a substitute for Gateway authorization.

## 3. Native driver mappings

| Framework | Native runtime objects | Approval pause/resume | Recovery |
|---|---|---|---|
| LangGraph | StateGraph + compiled graph | interrupt() / Command(resume=...) | Checkpointer and tenant-qualified thread_id; CI uses AsyncPostgresSaver |
| OpenAI Agents SDK | Agent + Runner + function_tool | needs_approval=True, RunState.approve/reject | RunState.to_json()/from_json() inside a trusted application checkpoint |
| Google ADK | LlmAgent + Runner + FunctionTool | require_confirmation=True; resume same invocation | DatabaseSessionService and resumable App session/invocation |

The tests use deterministic model implementations that subclass each SDK's actual Model or BaseLlm interface. They do not make external model API calls and do not mock the framework runner.

## 4. Six mandatory scenarios

Each framework runs the same six scenarios:

1. **T1 — Tenant isolation:** cross-tenant run/session/checkpoint lookup is denied or returns no resource; altered trusted context cannot invoke a tool.
2. **T2 — Unauthorized tool-call rejection:** the native framework reaches the shared Gateway; DENY is recorded and the effect ledger remains unchanged.
3. **T3 — Workflow interruption and recovery:** execution pauses at the framework's native approval boundary; no effect occurs before approval; Gateway authorization is still mandatory after approval.
4. **T4 — Recovery after driver restart:** a new driver restores pending execution state using a durable checkpoint/session store and safely resumes.
5. **T5 — Idempotency under concurrency:** concurrent retries through the governed bridge return one stable receipt and produce one committed reference effect.
6. **T6 — Audit completeness and integrity:** source runtime/version and required lifecycle events are present; the append-only reference audit hash chain verifies and detects test-only tampering.

T4 uses PostgreSQL for LangGraph's durable checkpointer, a server-owned serialized RunState checkpoint for OpenAI Agents SDK, and SQLite-backed ADK DatabaseSessionService for the ADK CI profile. SQLite is a test fixture, not an approved production tenant-isolation decision.

## 5. Evidence and CI

Pinned top-level framework versions are listed in requirements-aras-native.txt. Run:

~~~bash
python -m pip install --requirement requirements-ci.txt
python -m pip install --requirement requirements-aras-native.txt
python scripts/run_aras_native_conformance.py
~~~

The runner creates one JUnit file per framework and a consolidated JSON report in artifacts/aras-native-conformance. A runtime is PASS only when exactly six tests execute with zero skips, failures, or errors. Missing SDK packages, skipped tests, or missing PostgreSQL recovery configuration are blocked/partial and never PASS. production_approval is always NOT_GRANTED.

The feature-branch GitHub Actions job starts a job-local PostgreSQL 16 service, installs the pinned native packages, executes the common suite, and uploads all JUnit and JSON evidence even when a test fails.

## 6. Current local execution

The local Python 3.13.5 environment passed the provider-neutral reference suite (**11 passed, 0 failed**). The native SDK packages could not be installed because the package index was unreachable. The native report therefore marks all three frameworks BLOCKED_NOT_EXECUTED (**six skips per framework**). This is not native framework conformance.

## 7. Production gaps

Native conformance is necessary but not sufficient for production approval. Production requires:
- approved PostgreSQL/RLS or dedicated tenant-isolated StateRepository and durable checkpoints;
- production IPL-integrated Tool Governance Gateway with identity, scope, policy, risk and response validation;
- outbox/inbox dispatch with idempotency, receipt verification and uncertain-outcome reconciliation;
- checkpoint encryption/integrity signatures, schema migration, retention and workflow-version compatibility;
- least privilege, workload identity, secret management, sandbox isolation, network egress policy, redaction and supply-chain controls;
- independent conformance attestation and explicit release approval.

No cloud resources are provisioned, no credentials are created, and no production runtime is activated by this change.
