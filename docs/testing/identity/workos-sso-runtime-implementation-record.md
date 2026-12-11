# WorkOS SSO Runtime Implementation Record

- Architecture: ARD-SSO-001 v1.0.1
- Test baseline: TST-SSO-001 v1.0.0
- Branch: feat/workos-sso-runtime-acceptance-20261211
- Runtime: Node.js 22.16.0
- SDK: @workos-inc/node 12.4.1
- Mode: Standalone WorkOS SSO API; AuthKit is not used

## Implemented boundaries

| Component | Responsibility |
|---|---|
| Express application | Main application mounts request-scoped session middleware before SSO routes. |
| Session persistence | Redis-backed Express session Store; production has no MemoryStore fallback. |
| Login transaction store | Redis state digest keys, browser-session binding, expiry, and atomic Lua consume. |
| Stateful orchestrator | Creates state and correlates each callback before profile and identity resolution. |
| IPL | Denies unknown operations and validates the pre-authenticated transaction context. |
| Tool Governance Gateway | Enforces pre-execution IPL ALLOW and post-execution WorkOS response validation. |
| WorkOS adapter | Encapsulates pinned SDK standalone SSO methods. |
| Local identity repository | Maps stable WorkOS profile ID within verified organization and tenant. |
| Application authorization | Evaluates tenant/user/resource/operation grants on protected requests. |
| Audit sink | Persists sanitized decision and identity-resolution metadata in PostgreSQL. |

## Security and deployment configuration

The runtime requires explicit values for state TTL, idle/absolute session lifetimes, cookie Secure/SameSite, session secret, trusted SSO connection allowlist, organization-to-tenant mapping, Redis, and PostgreSQL.

The example file contains local-development placeholders, not approved production values. Production requires HTTPS, Secure cookies, explicit reverse-proxy trust, shared stores, least-privilege credentials, and an approved identity mapping/provisioning process.

Browser-supplied organization/connection values are not forwarded to WorkOS. Local identity auto-provisioning is disabled. Email/domain is not used as the identity key. The browser redirect is not routed through the Tool Governance Gateway; the server-side code exchange is governed. Pre-authentication browser session persistence occurs before login state/redirect creation. The application session is rotated only after profile, organization, connection, and local identity validation.

## CI execution evidence

- CI run: https://github.com/sixthu98-dev/agentic_ai_automated_workflows/actions/runs/48779136091
- Tested commit: 09803bf9512aae12a29fd06e46e9ddc2992b1fb1
- JUnit/provenance artifact: artifact 16518179825
- Result: 26 total cases; 25 passed, 0 failed, 1 skipped.
- SSO-001 through SSO-020: all 20 executed cases passed.
- Redis multi-instance shared-session/state integration: passed.
- PostgreSQL tenant-scoped identity/permission/audit integration: passed.
- JavaScript syntax validation and database migration: passed.
- Provenance records exact repository, branch, commit, Node runtime, SDK version, test specification, and result.

## Outstanding acceptance conditions

- COMPAT-003 was skipped because package-lock.json is not committed. CI used npm install, not npm ci; reproducible clean-install acceptance is outstanding.
- Live WorkOS Test Organization staging E2E has NOT RUN. CI uses deterministic fake WorkOS responses for SSO route tests; it does not prove a real customer IdP connection.
- Independent technical review of runtime enforcement is NOT RECORDED.
- Production configuration, operational monitoring, store HA/TLS, and deployment readiness are NOT ACCEPTED.

## Current status

- Runtime source: IMPLEMENTED ON FEATURE BRANCH.
- Executable SSO test cases: 20/20 PASS in the recorded CI run.
- Overall executable suite: 25 PASS / 0 FAIL / 1 SKIP.
- Gate A: PASS — specification baseline unchanged.
- Gate B: NOT ACCEPTED — real WorkOS staging E2E and independent review remain outstanding.
- Gate C: PARTIAL — CI execution and evidence passed; lockfile/COMPAT-003 reproducibility condition remains outstanding.
- Independent acceptance: NOT ACCEPTED.
- Production readiness: NOT ESTABLISHED.
