# WorkOS SSO Runtime Implementation Record

- Architecture: ARD-SSO-001 v1.0.1
- Test baseline: TST-SSO-001 v1.0.0
- Runtime branch: feat/workos-sso-runtime-acceptance-20261211
- Verified runtime commit: 95ab75dbb86eea58e58df93ef7dfae8f49cdf853
- Runtime: Node.js 22.16.0
- SDK: @workos-inc/node 12.4.1
- Browser test driver: Playwright 1.65.2
- Mode: Standalone WorkOS SSO API; AuthKit is not used

## Implemented runtime boundaries

| Component | Responsibility |
|---|---|
| Express application | Main application mounts request-scoped session middleware before SSO routes. |
| Session persistence | Redis-backed Express session Store; production does not use MemoryStore. |
| Login transaction store | Redis state-digest keys, browser-session binding, expiry, and atomic Lua consume. |
| Stateful orchestrator | Creates state and correlates callbacks before profile and identity resolution. |
| IPL | Denies unknown operations and validates the pre-authenticated transaction context. |
| Tool Governance Gateway | Enforces pre-execution IPL ALLOW and post-execution WorkOS response validation. |
| WorkOS adapter | Encapsulates pinned SDK standalone SSO methods. |
| Local identity repository | Maps stable WorkOS profile ID within verified organization and tenant. Unknown profiles are persisted as PENDING and denied. |
| Application authorization | Evaluates tenant/user/resource/operation grants on protected requests. |
| Audit sink | Persists sanitized decision and identity-resolution metadata in PostgreSQL. |
| Readiness | /healthz is liveness; /readyz fails closed unless Redis and PostgreSQL probes succeed. |

## Security and deployment configuration

The runtime requires explicit values for state TTL, idle/absolute session lifetimes, cookie Secure/SameSite, session secret, trusted SSO connection allowlist, organization-to-tenant mapping, Redis, and PostgreSQL. Production callback URIs must use HTTPS.

Browser-supplied organization/connection values are not forwarded to WorkOS. Local identity auto-provisioning is disabled. Email/domain is not used as the identity key. The browser redirect is not routed through the Tool Governance Gateway; server-side code exchange is governed. Pre-authentication browser session persistence occurs before state/redirect creation. Session rotation happens only after provider profile, organization, connection, and local identity validation.

The pending-link table records unlinked external profile references for controlled review. A production admin approval workflow is not yet implemented. The E2E test performs a database fixture link in an ephemeral CI database only; that is not production approval evidence.

## Final CI evidence for the current runtime branch head

- Feature-branch workflow run: https://github.com/sixthu98-dev/agentic_ai_automated_workflows/actions/runs/48781748646
- PR verification run: https://github.com/sixthu98-dev/agentic_ai_automated_workflows/actions/runs/48781756112
- Tested feature commit: 95ab75dbb86eea58e58df93ef7dfae8f49cdf853
- Feature-branch JUnit/provenance artifact: 16522155447
- PR JUnit/provenance artifact: 16521086828
- JUnit result: 30 total test cases; 30 passed; 0 failed; 0 skipped.
- COMPAT-001/002/003: PASS.
- SEC-CONFIG-001/002 and SEC-LOG-001: PASS.
- SSO-001..SSO-020: PASS.
- Redis multi-instance shared-session/state integration: PASS.
- PostgreSQL identity/permission/audit integration: PASS.
- Unknown-profile PENDING/no-auto-provision integration: PASS.
- PRD-001/002 readiness checks: PASS.
- Clean npm ci, JavaScript syntax validation, and PostgreSQL migration: PASS.
- Provenance binds repository, branch, exact commit SHA, Node runtime, SDK version, test specification, and result.

The feature-branch provenance metadata records repository sixthu98-dev/agentic_ai_automated_workflows, branch feat/workos-sso-runtime-acceptance-20261211, commit 95ab75dbb86eea58e58df93ef7dfae8f49cdf853, Node 22.16.0, SDK 12.4.1, test specification TST-SSO-001 v1.0.0, and result success.

## Staging E2E status

A manual GitHub Actions workflow and Playwright test are committed:
- Workflow: .github/workflows/workos-sso-staging-e2e.yml
- Test: test/staging/workos-sso.e2e.test.js
- Runbook: docs/testing/identity/workos-sso-staging-e2e-runbook.md

The live workflow requires the workos-sso-staging GitHub Environment secrets and WorkOS Staging Test IdP connection. Those account-specific secrets have not been configured or exposed to this session. The actual staging Test IdP E2E has NOT RUN. Mock-provider CI is not a substitute.

## Current acceptance status

- Gate A: PASS — specification baseline remains unchanged.
- Gate B: NOT ACCEPTED — real staging Test IdP E2E and independent reviewer approval remain outstanding.
- Gate C: PASS — committed lockfile, clean npm ci, 30/30 JUnit tests, integration evidence, and commit-bound provenance are verified for the current runtime code.
- Independent Acceptance: NOT RECORDED — separate qualified reviewer required.
- Production Readiness: NOT ESTABLISHED — see the production readiness checklist for remaining infrastructure, security, operational, and approval blockers.
