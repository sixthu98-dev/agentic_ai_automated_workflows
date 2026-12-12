# Gate 1 Runtime Bootstrap — Implementation Boundary

- Status: Initial implementation scaffold
- Canonical specification authority:
  - `gate-1-identity-governance/CANONICAL-MODULE-MAP.md`
  - `gate-1-identity-governance/COMPONENT-SPECIFICATION.md`
- Runtime implementation: `integrations/github/gate1/governance.py`
- Deterministic tests: `tests/test_gate1_governance_runtime.py`
- CI workflow: `.github/workflows/gate1-governance-unit-tests.yml`

## Implemented boundary

The evaluator returns ordered, module-attributed decisions for G1-M01 Identity Validation, G1-M02 PAT Access Restriction, G1-C01 Credential & Resource Scope Binding, G1-M03 Credential Lifecycle, and G1-M04 Approval Governance.

All evidence is injected through typed data contracts. The evaluator has no network client, credential resolver, secret-store dependency, or GitHub executor. It is a policy/evidence evaluation component, not the system-wide IPL decision engine and not the Tool Governance Gateway.

## Explicit limitations

- Enterprise PAT settings and approval modes are accepted as externally verified evidence; they are not fetched or cryptographically attested by this package.
- Principal, credential, installation, and approval evidence authenticity depends on production adapters that are not included here.
- The current tests use deterministic synthetic evidence only.
- Classic PAT expiry is validated when supplied; the policy does not infer a default expiration for Classic PAT.
- The fine-grained PAT 366-day limit is a configurable default and must be replaced or tightened by verified Enterprise/Organization policy where applicable.
- No live GitHub API calls, secret resolution, external writes, or production activation are performed.
- CI PASS establishes only this unit-test suite's behavior for this commit. It does not establish independent acceptance or production enforcement.

## Required next adapters

1. Trusted authentication verifier (issuer, audience, subject, freshness, revocation and workload binding).
2. GitHub identity and credential verification adapter.
3. Enterprise/Organization PAT access and approval policy evidence adapter.
4. Credential-type-specific lifecycle evidence adapter, including App-token `expires_at`.
5. Authoritative repository ID, installation selection and granted-permission adapter.
6. Approval authority, replay and revocation adapter.
7. Gateway integration, response validation, durable audit and state persistence.
8. Production integration and independent verification evidence.
