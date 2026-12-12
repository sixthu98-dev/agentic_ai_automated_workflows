# WorkOS SSO Runtime Acceptance

Standalone WorkOS SSO reference runtime using Node.js, Express, the WorkOS Node SDK, Redis, and PostgreSQL.

## Runtime baseline

- Node.js 22.16.0; pinned WorkOS Node SDK @workos-inc/node 12.4.1.
- Standalone WorkOS SSO APIs only; AuthKit is not used.
- Main Express app mounts request-scoped session middleware before SSO routes.
- Redis stores application sessions and single-use login transactions; callback state consumption is atomic.
- PostgreSQL stores active identity links, pending unlinked profile references, application permissions, and sanitized audit events.
- Trusted connection allowlist and organization-to-tenant mapping are loaded from server configuration.
- Unknown WorkOS profiles are recorded as PENDING and denied; account auto-provisioning is disabled.
- Protected-resource authorization is evaluated separately after authentication.
- Server-side WorkOS code exchange passes through IPL and the Tool Governance Gateway.
- /healthz is process liveness; /readyz verifies Redis and PostgreSQL dependencies and fails closed.

## Local setup

1. Install Node.js 22.16.0 and Docker Compose.
2. Copy .env.example to .env; replace every placeholder with staging-only test values.
3. Start Redis/PostgreSQL using docker compose up -d.
4. Install the committed dependency graph using npm ci.
5. Apply schema: psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/001_identity_security.sql.
6. Insert an approved local identity link and permission using a reviewed admin process.
7. Start using npm start.

The service does not auto-provision users. Every WorkOS profile must map to exactly one active local identity in its validated organization and tenant.

## Routes

- GET /auth/sso/login/:providerKey — starts the configured SSO connection.
- GET /auth/sso/callback — consumes state, exchanges the code, validates profile/org/connection, resolves local identity, and rotates the session.
- GET /auth/session — returns minimal authenticated-session metadata and a session-bound CSRF token.
- POST /auth/logout — validates CSRF and destroys the server-side session.
- GET /api/resources/:resource/:operation — evaluates local tenant/user/resource/operation permission.
- GET /healthz — process liveness.
- GET /readyz — Redis/PostgreSQL dependency readiness.

## Verification

- npm ci installs exactly the committed lockfile dependency graph.
- npm run check validates JavaScript syntax.
- npm test runs the local node:test suite.
- npm run test:ci emits JUnit XML under artifacts/test-evidence.
- The main CI workflow starts Redis and PostgreSQL, applies migrations, runs integration tests, and uploads JUnit plus commit-bound provenance.
- .github/workflows/workos-sso-staging-e2e.yml is manually dispatched and requires the workos-sso-staging GitHub Environment secrets. It uses the real WorkOS staging Test IdP and is not part of the mock-provider CI suite.

Read docs/testing/identity/workos-sso-staging-e2e-runbook.md before dispatching the live staging workflow. Read docs/architecture/identity/workos-sso-production-readiness-checklist.md before any production deployment.

## Security notes

OAuth state and session identifiers are hashed before transaction storage/binding. Raw state, authorization code, access token, API key, and session secret are excluded from audit metadata. The WorkOS access token is discarded and not persisted in the application session.

Production requires HTTPS, Secure cookies, explicitly configured reverse-proxy trust, Redis/PostgreSQL TLS and least-privilege credentials, backups/restore evidence, monitoring, rate limiting, reviewed identity-link administration, and independent security approval. Values in .env.example are development placeholders, not production approvals.

## Acceptance status

Runtime and integration CI has passed at the documented commit. Real WorkOS staging E2E, independent acceptance, and production readiness are separate gates and remain unaccepted until their respective evidence and approvals are recorded.
