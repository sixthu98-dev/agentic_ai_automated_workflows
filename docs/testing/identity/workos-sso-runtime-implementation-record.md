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
| Stateful orchestrator | Creates state and correlates every callback path before profile and identity resolution. |
| IPL | Denies unknown operations and validates the pre-authenticated transaction context. |
| Tool Governance Gateway | Enforces pre-execution IPL ALLOW and post-execution WorkOS response validation. |
| WorkOS adapter | Encapsulates pinned SDK standalone SSO methods. |
| Local identity repository | Maps stable WorkOS profile ID within verified organization and tenant. |
| Application authorization | Evaluates tenant/user/resource/operation grants on protected requests. |
| Audit sink | Persists sanitized decision and identity-resolution metadata in PostgreSQL. |

## Security and deployment configuration

The runtime requires explicit values for state TTL, idle/absolute session lifetimes, cookie Secure/SameSite, session secret, trusted SSO connection allowlist, organization-to-tenant mapping, Redis, and PostgreSQL.

The example file contains local-development placeholders, not approved production values. Production requires HTTPS, Secure cookies, explicit reverse-proxy trust, highly available shared stores, least-privilege credentials, and an approved identity mapping/provisioning process.

Browser-supplied organization/connection values are not forwarded to WorkOS. Local identity auto-provisioning is disabled. Email/domain is not used as the identity key. Browser redirect is not routed through the Tool Governance Gateway; the server-side code exchange is governed. Session rotation occurs only after profile, organization, connection, and local identity validation.

## Test coverage and limits

The executable suite defines SSO-001 through SSO-020. Unit/in-process integration tests use a deterministic fake provider. Redis and PostgreSQL integration tests exercise the shared stores and persistence adapter when service URLs are set.

COMPAT-001/002 and SEC-CONFIG-001/SEC-LOG-001 have automated checks. COMPAT-003 is explicitly skipped until a reviewed package-lock.json is committed.

No real WorkOS staging E2E is run by this workflow. A WorkOS Test Organization, registered callback, and protected staging secrets are required before claiming live provider E2E.

## Acceptance status

- Runtime source: IMPLEMENTED ON FEATURE BRANCH.
- SSO-001..SSO-020 tests: AUTHORED; execution must be verified by CI.
- Shared-store integration: AUTHORED; CI must show Redis/PostgreSQL cases executed, not skipped.
- Staging WorkOS E2E: NOT RUN.
- Committed npm lockfile: NOT PRESENT; reproducible dependency graph not accepted.
- Gate B: NOT ACCEPTED pending test execution, mandatory assertions, and staging E2E review.
- Gate C: NOT ACCEPTED pending CI run, JUnit/artifact inspection, committed lockfile, and provenance review.
- Independent acceptance: NOT ACCEPTED.
- Production readiness: NOT ESTABLISHED.
