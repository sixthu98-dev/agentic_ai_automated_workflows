# Five-Boundary Runtime Validation Contract

**Status:** Implemented on feature branch; **NOT ACCEPTED pending candidate CI and independent evidence review**  
**Policy:** Fail closed; missing, stale, unverifiable, or contradictory evidence is a failure.  
**Base commit:** `9ec287bfaf800347a7c911effb2d59f1cd9b9bb5` (`main`, 2026-12-12)  
**Implementation branch:** `feat/five-boundary-runtime-validation-20261212`

## 1. Control flow

```text
Runtime Configuration
        |
        v
Dependency Integrity
        |
        v
Local Runtime Validation
        |
        v
Diagnostic Evidence
        |
        v
CI Verification
        |
        v
Independent Acceptance
        |
        v
Authorized Release
```

Each boundary consumes evidence from the preceding boundary. A downstream PASS must not override an upstream FAIL or NOT_VERIFIED state. Independent acceptance is separate from CI execution; authorized release is a separate control decision.

## 2. Boundary acceptance matrix

| Boundary | Required evidence | Acceptance condition | Failure behavior |
|---|---|---|---|
| Runtime Configuration | Dev Container definition; canonical runtime manifest; CI runtime declarations; effective runtime versions | Declared and effective versions, user, lifecycle commands, and ports agree | FAIL; stop dependent validation |
| Dependency Integrity | Node lockfile; exact Python dependency pins; install logs; SHA-256 manifest | Clean reproducible install succeeds; hashes match the tested source revision | FAIL; do not continue |
| Local Runtime | Container build/start result; effective remote user; Node/npm/Python versions; lifecycle result; smoke-test output | Container starts as configured and required runtime checks succeed | FAIL; preserve logs and stop |
| Diagnostic Interface | Sanitized JSON report; source SHA; config/dependency hashes; per-check status | Schema-valid, revision-bound, complete, and contains no secrets | FAIL; evidence unusable |
| CI Evidence | JUnit XML; diagnostic JSON; validation report; SHA-256 manifest; run identity; source SHA; artifact reference | Required CI jobs pass and all required artifacts are present, non-empty, hash-verifiable, and revision-bound | REJECT acceptance |

## 3. Implementation on this branch

| Boundary | Implementation | Evidence emitted / checked |
|---|---|---|
| Runtime Configuration | `runtime-manifest.json` defines Node 22, Python 3.12 CI runner, Dev Container image, remote user, and install command; workflow compares manifest and Dev Container values | Manifest contract assertions; effective Node/Python versions |
| Dependency Integrity | Dev Container `postCreateCommand` changed to `npm ci`; existing `package-lock.json` and exact Python pins retained | npm lockfile v3 check; lockfile and dependency-manifest SHA-256 |
| Local Runtime | Existing Dev Container build/start, user, Node/npm, GitHub CLI, npm dependency tree, Node tests, and port-3000 smoke checks retained | Build/runtime logs and per-check diagnostic results |
| Diagnostic Interface | `scripts/runtime_diagnostics.cjs` emits schema-versioned sanitized JSON and JUnit XML; missing source SHA or failed checks produce FAIL | `runtime-diagnostics.json`, `runtime-diagnostics.xml` |
| CI Evidence | Dev Container workflow binds report to `github.sha`, run ID, and attempt; hashes report, JUnit, and input manifests; verifies checksums before upload | `SHA256SUMS.txt` and Actions artifact `devcontainer-node22-evidence-<run>-<attempt>` |

The diagnostic is a runtime CLI, not an application health endpoint. Port 3000 remains an ephemeral HTTP smoke server and is not represented as application health.

## 4. Evidence and acceptance rules

Allowed boundary states:

- `NOT_RUN`: no execution evidence exists.
- `PASS`: all required checks and evidence validations succeeded.
- `FAIL`: a check failed or evidence is contradictory.
- `NOT_VERIFIED`: evidence is unavailable, incomplete, stale, or cannot be independently checked.

The diagnostic currently evaluates nine checks: source commit SHA, Node major version, remote user, Dev Container image, lifecycle install command, Node lockfile v3/hash, Python CI runner version, `node_modules` presence, and `npm ls --depth=0`.

Only five consecutive PASS boundary results may be submitted for independent acceptance. Any FAIL or NOT_VERIFIED blocks acceptance. CI success alone does not imply independent acceptance or deployment authorization.

## 5. Remaining limitations

- Python requirements are exact-version pinned but are not yet a fully hash-locked requirements set.
- Independent artifact download and verification must still be performed against the candidate workflow run.
- No application service/health endpoint is configured; the port test is only a container networking smoke test.
- Branch protection could not be independently read through the current GitHub integration; its enforcement state remains NOT_VERIFIED.
- No deployment target, environment name, release workflow, or environment-specific approval/credential contract was established. Deployment remains BLOCKED.

## 6. Security requirements

- Keep `main` read-only; implementation changes remain on a feature branch.
- Keep CI permissions least-privilege and pin third-party Actions to full commit SHAs.
- Diagnostics must not print environment variables, tokens, credentials, or secret-bearing configuration.
- Hash exact evidence bytes and bind reports to source SHA, workflow run ID, and run attempt.
- Never synthesize PASS when a command, report, artifact, or hash is missing.
- Preserve failed-run evidence for diagnosis; do not overwrite archived evidence.

## 7. Current decision

**Overall status: NOT ACCEPTED; deployment BLOCKED.**

The feature branch contains the runtime manifest, lockfile-based Dev Container install, executable diagnostic, tests, and CI artifact integration. Acceptance remains pending the new candidate CI run and independent evidence review. Deployment additionally requires a named target environment and its approval/credential contract.
