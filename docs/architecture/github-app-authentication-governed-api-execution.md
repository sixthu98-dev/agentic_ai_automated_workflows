# GitHub App Authentication & Governed API Execution Architecture

**Status:** Architecture and reference implementation draft  
**Policy:** Fail closed  
**Target:** Feature branch `feat/github-app-governed-api-20261211`

## 1. Purpose

Define a least-privilege, auditable execution path for GitHub App authentication and GitHub REST API operations. App authentication establishes a machine identity; it does not itself authorize repository actions. IPL policy evaluation and the Tool Governance Gateway remain mandatory for every outbound GitHub API operation, including the installation-token exchange.

## 2. Canonical architecture

```text
GitHub App Identity
       |
       v
JWT Provider (local RS256 signing)
       |
       v
IPL Governance (identity, goal, scope, policy, risk)
       |
       v
Tool Governance Gateway (pre-execution enforcement)
       |
       +----> Installation Token Exchange (GitHub API)
       |              |
       |              v
       |       Response Validator
       |              |
       |              v
       |       Scoped Token Cache
       |
       v
GitHub API Request (installation token)
       |
       v
Response Validator
       |
       v
Audit Persistence
```

**Important boundary:** JWT generation is a local cryptographic operation. Exchanging the JWT for an installation access token is an external GitHub API operation and MUST pass IPL governance and the Tool Governance Gateway. Subsequent GitHub API calls MUST independently pass the same pre-execution boundary. Token acquisition is not a blanket authorization for later operations.

## 3. Component responsibilities

| Component | Responsibility | Must not |
|---|---|---|
| GitHub App Identity | Hold App ID, installation ID, private-key reference, and approved installation scope | Treat an App identity as a human actor |
| JWT Provider | Sign short-lived RS256 App JWTs | Call GitHub APIs or decide repository permissions |
| IPL Governance | Evaluate actor, goal, operation, repository scope, permission scope, risk, policy, and approval requirements | Execute the API request |
| Tool Governance Gateway | Enforce ALLOW / DENY / MODIFY / ESCALATE before network I/O | Bypass IPL or infer missing permissions |
| Installation Token Provider | Request, validate, and cache short-lived installation tokens | Broaden installation scope or elevate permissions |
| GitHub API Client | Submit approved GitHub REST operations | Call the network outside the Gateway |
| Response Validator | Validate HTTP status, content type, JSON shape, token expiry, and operation-specific response contract | Treat HTTP 2xx alone as semantic success |
| Audit Persistence | Record decision, operation, actor, scope, outcome, trace/correlation ID, and response digest | Persist private keys, JWTs, or access-token values |

## 4. Authentication and authorization sequence

1. Resolve the configured GitHub App identity and installation binding.
2. Generate a short-lived RS256 JWT locally. Keep its lifetime within GitHub's documented limit; use a small clock-skew allowance.
3. Construct an explicit operation envelope for `POST /app/installations/{installation_id}/access_tokens`.
4. IPL evaluates the operation and requested repository/permission subset.
5. Tool Governance Gateway enforces the decision. Unknown policy, missing identity, invalid scope, or unavailable governance means DENY.
6. Only after ALLOW, send the JWT-authenticated token exchange request.
7. Validate the response and cache the installation token only until its actual expiry, with a safety margin.
8. For each resource API operation, evaluate and authorize again; attach the installation token only after the gateway decision.
9. Validate the GitHub response and persist a redacted audit record.

## 5. Least-privilege controls

- Restrict token creation to the intended installation.
- Request only required repository IDs and permission subsets; never request broader access than the App installation grants.
- Reject unknown repositories, unsupported permissions, malformed identifiers, and empty/ambiguous operation scopes.
- Keep App private keys in a secret manager or protected runtime secret store. Never commit keys or paste them into chat, logs, artifacts, or audit records.
- Do not log JWTs, installation tokens, authorization headers, or private-key material.
- Token cache keys must include installation identity and the normalized requested scope. Do not reuse a broader token for a narrower request without an explicit policy decision.
- Treat token expiry, revocation, and API authorization failures as explicit state transitions; do not silently fall back to a user token or PAT.

## 6. Governance decision contract

| Decision | Gateway behavior |
|---|---|
| ALLOW | Execute the exact validated request |
| DENY | Do not perform network I/O |
| MODIFY | Revalidate the modified request and require an explicit policy result before execution |
| ESCALATE | Stop and await an authorized approval path; do not execute |

The reference implementation supports ALLOW and fail-closed DENY. MODIFY and ESCALATE remain explicit extension points and are not silently treated as ALLOW.

## 7. Audit contract

Minimum audit fields:

- `event_type`, `timestamp`, `trace_id`
- `app_id`, `installation_id`, `actor_type`
- `operation`, `resource`, `repository_scope`, `requested_permissions`
- `ipl_decision`, `gateway_decision`, `http_status`, `validation_status`
- `response_sha256`, `duration_ms`

Never persist credential values. Audit persistence failure is fail-closed for operations configured as requiring durable audit-before/after execution; the production adapter must define the exact transactional/outbox semantics.

## 8. Reference implementation boundary

The accompanying Python module is a small, dependency-pinned reference adapter. It provides RS256 JWT creation, gateway-mediated token exchange and API requests, response validation, and a redacted audit interface. It is not a production deployment package: production still requires a managed secret source, durable audit repository, concrete IPL policy engine, network/TLS controls, rate-limit handling, rotation/revocation procedures, and independent security review.

## 9. Independent acceptance and production readiness evidence

Independent acceptance and production readiness are separate release controls. The independent review protocol is in `docs/acceptance/github-app-independent-acceptance.md`; production evidence requirements are in `docs/operations/github-app-production-readiness-evidence.md`.

The machine-readable manifest is `evidence/github-app-release-evidence.json`. The validator `scripts/validate_github_app_release_evidence.py` provides:
- `structural` mode to validate the manifest shape without claiming acceptance.
- `release` mode to require a distinct independent reviewer, an APPROVED GitHub review for the exact candidate SHA, all PR-01 through PR-14 evidence records, and all required production owner sign-offs.

CI intentionally verifies that the current incomplete manifest is rejected by release mode. A passing CI job proves the gate behaves fail-closed; it does NOT mean the release gate has passed.

## 10. Acceptance gates

### Gate A — Specification
- [x] Distinguish App authentication from installation authorization.
- [x] Govern token exchange and every resource API call.
- [x] Define least-privilege, fail-closed, response-validation, and audit invariants.

### Gate B — Runtime reference
- [ ] JWT signing uses RS256 and short expiry.
- [ ] Token exchange cannot bypass IPL/Gateway.
- [ ] Resource calls cannot bypass IPL/Gateway.
- [ ] Denied operations perform no network I/O.
- [ ] Secrets are redacted and never persisted in audit records.
- [ ] Token scope and expiry are validated.

### Gate C — CI evidence
- [ ] Python syntax and unit tests pass on the exact feature commit.
- [ ] JUnit evidence artifact is uploaded and tied to the commit SHA.
- [ ] Negative tests prove fail-closed behavior.

### Independent acceptance
Not recorded. Must be performed by a reviewer other than the implementation author.

### Production readiness
Not established. Passing unit tests or CI does not prove GitHub App installation configuration, production secret management, organization policy, or production runtime enforcement.
