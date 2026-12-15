# Authenticated Tenant Context Enforcement

## Status

Feature-branch implementation draft. This change is not production security acceptance until the trusted connection-broker deployment, key custody, and PostgreSQL integration CI have been verified.

## Trust model

1. The ingress identity provider issues a signed JWT.
2. The trusted broker verifies signature, fixed algorithm allowlist, issuer, audience, expiry, issued-at, and subject.
3. The broker resolves the JWT subject through a server-side principal-to-tenant mapping. Caller-supplied tenant IDs are never authorization inputs.
4. Only the broker holds the tenant-context signing key. It signs a short-lived context bound to tenant, principal, key ID, timestamp, and nonce.
5. PostgreSQL stores the verification key in a private schema. The database runtime role receives no access to that table; it receives only EXECUTE on the SECURITY DEFINER verification function.
6. The RLS policy trusts the tenant ID only when the signature validates and the timestamp is within the configured 60-second window.

## SQL safety

- Bind data values using the database driver's parameter API (for psycopg, `%s` placeholders and a separate parameter tuple).
- Never interpolate values into SQL using f-strings, `%`, string concatenation, or `.format()`.
- Dynamic identifiers must use the driver's identifier-composition API and an explicit allowlist; bind parameters do not substitute identifiers.
- `scripts/check_sql_safety.py` is a narrow AST lint for obvious interpolation at `.execute()` / `.executemany()` call sites. It is not a proof of parameterization and does not replace code review.

## Key custody and operational requirements

- The signing key must exist only in the trusted broker secret store and the PostgreSQL owner-controlled key table.
- Do not inject the signing key into ordinary API workers, logs, telemetry, CI artifacts, or the database runtime role.
- Rotate keys by adding a new key ID, switching the broker to sign with it, then deactivating the old key after the maximum context lifetime.
- Keep migration-owner credentials separate from runtime credentials.
- Do not grant the runtime role membership in tenant roles or broad `SET ROLE` capability.
- Use a dedicated broker-owned connection pool; do not expose raw database credentials to untrusted request handlers.

## Acceptance gates

- Valid issuer/audience/signature and mapped subject resolve to exactly one tenant.
- Missing, expired, invalid, wrong-audience, wrong-issuer, or unmapped identities fail closed before database access.
- The runtime database role cannot read signing-key material.
- A tenant-A signature cannot be reused after changing only the tenant GUC to tenant B.
- Missing, malformed, expired, or invalid signatures produce no visible tenant rows and reject writes.
- A broker-signed tenant-B context can access only tenant-B rows.
- FORCE RLS remains enabled and the runtime role is neither SUPERUSER nor BYPASSRLS.
- Static SQL safety validation and full regression CI pass with retained JUnit evidence.

## Explicit limitation

The current branch adds the verification primitives and CI-oriented database policy. It does not yet deploy a standalone trusted connection-broker service or wire the existing HTTP orchestrator route to that broker. The signing key must not be placed in that route's environment as a shortcut; production integration requires a separately authenticated broker boundary.
