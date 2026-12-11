# WorkOS SSO Runtime Acceptance

Standalone WorkOS SSO reference runtime using Node.js, Express, the WorkOS Node SDK, Redis, and PostgreSQL.

## Runtime baseline

- Node.js 22.16.0; the pinned WorkOS SDK requires Node.js 22.11 or newer.
- Standalone SSO APIs only; AuthKit is not used.
- Main Express application mounts request-scoped session middleware before SSO routes.
- Redis stores application sessions and single-use login transactions.
- PostgreSQL stores local identity links, application permissions, and audit events.
- Trusted connection allowlist and organization-to-tenant mapping are loaded from server configuration.
- Protected-resource authorization is evaluated separately after authentication.
- Server-side WorkOS code exchange passes through IPL and Tool Governance Gateway.

## Local setup

1. Install Node.js 22.16.0 and Docker Compose.
2. Copy .env.example to .env and replace every placeholder.
3. Start dependencies with docker compose up -d.
4. Install with npm install.
5. Apply schema: psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/001_identity_security.sql
6. Seed an approved identity link and application permission using the implementation record.
7. Start using npm start.

The service does not auto-provision users. Every WorkOS profile must map to exactly one active local identity in its validated tenant.

## Routes

- GET /auth/sso/login/:providerKey — starts the configured SSO connection.
- GET /auth/sso/callback — validates state, exchanges the code, validates profile and organization, resolves identity, and rotates the session.
- GET /auth/session — returns minimal session metadata and a session-bound CSRF token.
- POST /auth/logout — validates CSRF and destroys the server-side session.
- GET /api/resources/:resource/:operation — evaluates local tenant/resource/operation permission.
- GET /healthz — liveness only, not dependency readiness.

## Verification

- npm run check validates JavaScript syntax.
- npm test runs local tests; Redis/PostgreSQL integration cases are skipped without their test URLs.
- npm run test:ci emits JUnit XML in artifacts/test-evidence.
- CI starts Redis and PostgreSQL and executes integration checks. It does not claim live WorkOS staging E2E.

Direct dependency versions are pinned in package.json. A committed npm lockfile is still required for reproducible-install acceptance. CI currently creates a run-specific lockfile with npm install and retains it as evidence; this is not a substitute for a reviewed, source-controlled lockfile.

## Security notes

OAuth state and session identifiers are hashed before transaction storage/binding. Raw state, authorization code, access token, API key, and session secret are excluded from audit metadata. The WorkOS access token is discarded and is not persisted in the application session.

Production requires HTTPS, Secure cookies, explicit reverse-proxy trust, Redis/PostgreSQL TLS and least-privilege credentials, monitored retention, and independently approved configuration values. Values in .env.example are development placeholders, not production approvals.
