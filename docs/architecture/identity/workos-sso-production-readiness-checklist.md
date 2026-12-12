# WorkOS SSO Production Readiness Checklist

- Architecture baseline: ARD-SSO-001 v1.0.1
- Runtime test baseline: TST-SSO-001 v1.0.0
- Runtime branch: feat/workos-sso-runtime-acceptance-20261211
- Decision: Production deployment is NOT APPROVED by this checklist alone.

## A. Environment separation

- [ ] Create and unlock the WorkOS Production environment.
- [ ] Generate a dedicated Production API key and store it in an approved secret manager.
- [ ] Use the Production Application Client ID.
- [ ] Recreate every real customer organization and SSO connection in Production; Staging organizations, connections, users, and keys do not carry over.
- [ ] Configure only Production callback redirect URIs using HTTPS.
- [ ] Verify Production API key, Client ID, organization IDs, connection IDs, and tenant mappings through a two-person change review.
- [ ] Confirm the Production environment contains no Test IdP connection or test-only organization.

## B. Identity and authorization governance

- [ ] Maintain a reviewed mapping from WorkOS organization_id + stable external profile ID to exactly one local tenant/user.
- [ ] Verify profile organization and connection against the server-side allowlist before identity resolution.
- [ ] Never use an email domain alone as an identity-link key.
- [ ] Unknown identities remain PENDING and are denied until an authorized operator approves the mapping.
- [ ] Implement and independently review the production administrative approval process for PENDING links. The current E2E test performs a test-fixture database link only; it is not a production admin approval workflow.
- [ ] Define deprovisioning, disabling, tenant transfer, duplicate identity, and rejected-link workflows.
- [ ] Verify resource authorization independently of authentication for each tenant/resource/operation.

## C. Session and application security

- [ ] Set SESSION_COOKIE_SECURE=true, HttpOnly, an approved SameSite policy, correct cookie domain/path, and HTTPS callback.
- [ ] Generate and rotate session secrets through the approved secret manager.
- [ ] Verify pre-authentication session persistence, state/session binding, one-time state consumption, callback state error handling, expiry, replay rejection, and session rotation.
- [ ] Verify absolute and idle session lifetimes with automated expiry tests.
- [ ] Configure TRUST_PROXY only for a known reverse-proxy topology; verify forwarded headers cannot be spoofed by untrusted clients.
- [ ] Add production-grade login/callback rate limiting, abuse monitoring, and alert thresholds. No Redis-backed rate limiter is included in the current runtime baseline.
- [ ] Complete CSRF review for all state-changing endpoints; the current sample explicitly protects logout but is not a complete production application API.
- [ ] Complete dependency vulnerability scanning, SAST, secret scanning, SBOM generation, and pinned-action/dependency review.

## D. Data and infrastructure controls

- [ ] Deploy Redis with TLS, authentication/ACLs, private network access, HA/failover, persistence policy, capacity limits, monitoring, and tested recovery.
- [ ] Deploy PostgreSQL with TLS, private network access, least-privilege service roles, backup/PITR, tested restore, and schema migration rollback.
- [ ] Review row/tenant isolation and database privileges. Current SQL schema does not itself implement PostgreSQL RLS policies.
- [ ] Define audit retention, access control, export, tamper-resistance, alerting, and deletion/retention policies. Current audit table is not a separately certified immutable ledger.
- [ ] Confirm no API key, authorization code, access token, session secret, raw OAuth state, or sensitive profile attributes appear in logs/traces.
- [ ] Configure platform health monitoring: /healthz for liveness and /readyz for Redis/PostgreSQL readiness.
- [ ] Configure CPU/memory/connection-pool/Redis latency/DB latency monitoring and on-call alerts.
- [ ] Complete backup, restore, failover, and regional recovery exercises.

## E. Deployment, operations, and change management

- [ ] Provide production hosting URL, DNS, TLS certificates, WAF/network controls, and exact callback registration.
- [ ] Provide deployment/IaC manifests, secret injection, migration runner, autoscaling/HA strategy, and rollback procedure.
- [ ] Add structured correlation IDs and monitoring; bind logs, audit events, deployment, and CI evidence to a trace/release identifier.
- [ ] Document incident response for compromised WorkOS API key, session secret, IdP connection, user identity link, Redis, or database.
- [ ] Establish SLOs for login success/failure, callback latency, dependency availability, session store errors, and authorization denials.
- [ ] Run staging load/chaos/recovery tests and review the result.
- [ ] Complete privacy/data retention review and customer/tenant isolation review.
- [ ] Execute controlled production smoke test before accepting customer traffic.

## F. Gate acceptance

| Gate | Required evidence | Current state |
|---|---|---|
| Gate A — Specification | Approved ARD/review/test specification and traceability | PASS — specification baseline |
| Gate B — Runtime | SSO-001..SSO-020 plus actual WorkOS staging Test IdP E2E, pending-link behavior, session rotation, resource authorization, logout | NOT ACCEPTED — live staging E2E not yet run |
| Gate C — CI | Committed lockfile, npm ci, syntax/migration/integration/unit tests, JUnit/provenance bound to exact commit | PASS at verified commit; final commit rerun required after latest readiness change |
| Independent Acceptance | Non-implementing reviewer, recorded findings, evidence review, explicit approval | NOT RECORDED |
| Production Readiness | All sections A–E complete, deployment evidence, security/operations approval, production smoke test | NOT ESTABLISHED |

## Required independent sign-off

| Role | Reviewer | Evidence/reference | Decision | Date |
|---|---|---|---|---|
| Identity/security reviewer | NOT ASSIGNED | Pending | NOT REVIEWED | — |
| Runtime/platform reviewer | NOT ASSIGNED | Pending | NOT REVIEWED | — |
| Operations owner | NOT ASSIGNED | Pending | NOT REVIEWED | — |
| Business/service owner | NOT ASSIGNED | Pending | NOT APPROVED | — |

The implementation author must not self-issue an Independent ACCEPT. Production Readiness remains blocked until independent sign-offs and production infrastructure evidence are recorded.
