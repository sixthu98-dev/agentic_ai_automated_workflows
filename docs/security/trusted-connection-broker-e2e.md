# Trusted Connection Broker — End-to-End Tenant Context

## Status

Feature-branch implementation. This is a deployable service boundary and CI integration prototype, not production acceptance. Production deployment still requires environment-specific secret-manager integration, TLS/service identity, operational key rotation, and security review.

## Trust boundaries

- The HTTP Orchestrator retains its own API authentication and holds only a broker-to-orchestrator service token.
- The Orchestrator forwards the caller's identity JWT to the broker over the private service network. It does not receive the PostgreSQL runtime credential or tenant-context HMAC key.
- The standalone Trusted Connection Broker verifies JWT signature, fixed algorithm (RS256 in the deployment factory), issuer, audience, expiry, issued-at and subject.
- The broker resolves the verified subject through the server-side principal-to-tenant mapping. A JWT tenant claim or caller-supplied tenant ID is ignored.
- Only the broker process holds the tenant-context signing key. The database has a verifier copy in the owner-controlled private key table; the runtime role has no access to that table.
- The broker owns a bounded PostgreSQL connection pool. It sets all signed context fields with bound set_config(..., true) calls inside one transaction, calls the database verifier, commits, and verifies that transaction-local context is cleared before returning the connection.
- The pool reset callback rolls back non-idle sessions and runs RESET ALL before a connection is reused.

## HTTP flow

1. Client calls the Orchestrator POST /v1/security/tenant-context/inspect using the Orchestrator API credential and supplies the identity JWT in X-Identity-Token.
2. Orchestrator authenticates its caller, then sends the JWT to the broker using X-Identity-Token and a separate X-Broker-Service-Token.
3. Broker authenticates the service caller, verifies the JWT and maps sub to one tenant.
4. Broker signs the tenant context and applies it to a broker-owned PostgreSQL connection.
5. PostgreSQL validates the HMAC through public.current_authenticated_tenant_id() and the FORCE RLS policy.
6. Broker verifies the transaction-local tenant GUC is cleared and returns only principal/tenant verification metadata.
7. Orchestrator validates the broker response and returns the minimal result.

The inspection endpoint demonstrates the authenticated identity-to-database-context path. It is not a general-purpose SQL proxy and does not expose arbitrary SQL execution.

## Secret custody

Mount these files into the broker container from a dedicated secret manager or protected host secret directory. Ensure the mounted files are readable by the non-root broker UID 10001 and are not writable by the container:

- broker_database_url — restricted PostgreSQL runtime credential, broker only.
- identity_jwt_verification_key — issuer public verification key for RS256.
- identity_jwt_issuer — exact expected issuer.
- identity_jwt_audience — exact broker audience.
- tenant_context_signing_key — at least 32 random bytes encoded as hex; broker only.
- broker_service_token — internal Orchestrator-to-broker credential.

Mount only broker_service_token into the Orchestrator container. Never mount the signing key, JWT verification material, database URL, or full broker secret directory into ordinary Orchestrator workers.

The same HMAC key must be provisioned into private.tenant_context_keys by a database owner/migration identity for PostgreSQL-side verification. Runtime database credentials must not be able to read, insert, update, or delete that table. Treat the database copy as verifier material, not as the broker's secret source of truth.

The mapping file is deployment configuration, not a client-controlled claim. Replace the example mapping with the identity-provider subjects and tenant IDs managed by the organization.

## Compose deployment

The broker is behind the tenant-security Compose profile and is not started by the default local stack. Provision the secret files first, then set:

- BROKER_SECRET_DIR to the broker-only secret directory.
- BROKER_CLIENT_TOKEN_FILE to the same service-token file, mounted read-only into the Orchestrator only.
- BROKER_PRINCIPAL_MAPPING_FILE to the reviewed principal-to-tenant JSON mapping.
- TRUSTED_CONNECTION_BROKER_URL to http://trusted-connection-broker:8002 on the private Compose network.

Then deploy the broker profile and Orchestrator together. The broker has no published host port. The example mapping file contains placeholders and must not be used as a production mapping.

## CI acceptance coverage

The PostgreSQL 16 integration job provisions a fresh test-only HMAC key and a restricted non-superuser, non-BYPASSRLS database role. It runs:

- Existing FORCE RLS same-tenant and cross-tenant read/write tests.
- A complete forged-GUC negative case: runtime credentials set every context GUC but cannot produce a valid HMAC.
- Broker service authentication and JWT subject mapping.
- A forged JWT tenant claim ignored in favor of the server-side mapping.
- End-to-end broker HMAC signing and PostgreSQL verification.
- Sequential tenant-A then tenant-B requests through a single-connection pool, with transaction-local context reset checked after each request.
- Unmapped principal and missing broker service authentication denials.

CI-generated keys are test fixtures only. Passing CI demonstrates the code path under the CI trust model; it does not prove production secret-manager isolation, host hardening, network identity, TLS, or organization IAM configuration.

## Remaining production gates

- Integrate the actual enterprise identity provider and its RS256 key rotation/JWKS policy.
- Provision and rotate broker/database verifier keys through the approved secret-management workflow.
- Enforce authenticated service identity and TLS/mTLS between Orchestrator and broker; the shared token in this prototype is a bootstrap control, not a complete workload-identity design.
- Provision a least-privilege PostgreSQL role and verify grants on the target production schema.
- Review connection pool lifecycle, timeouts, saturation, failover and shutdown under load.
- Add replay policy for signed nonces if the threat model requires single-use context; the current verifier enforces a 60-second freshness window but does not persist nonce consumption.
- Run penetration testing and an independent security review before production rollout.

## Governance

This work is based on PR #27's feature-branch head. It is isolated on feat/trusted-connection-broker-e2e; main is not modified. Keep the follow-up PR Draft until all CI checks and the production gates above have been reviewed.
