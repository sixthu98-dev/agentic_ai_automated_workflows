# Five-Boundary Runtime Validation Contract

**Status:** Architecture/implementation baseline — **NOT ACCEPTED**  
**Policy:** Fail closed; missing, stale, unverifiable, or contradictory evidence is a failure.  
**Base commit inspected:** `9ec287bfaf800347a7c911effb2d59f1cd9b9bb5` (`main`, 2026-12-12)  
**Scope:** Runtime configuration, dependency integrity, local runtime, diagnostic interface, and CI evidence for this repository.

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
| Runtime Configuration | Dev Container definition; canonical Node and Python runtime manifest; CI runtime declarations; effective runtime versions | Declared and effective versions, user, lifecycle commands, and ports agree | FAIL; stop dependent validation |
| Dependency Integrity | Node lockfile; exact Python dependency pins/lock; install logs; lockfile SHA-256 values | Clean, reproducible install succeeds from committed lock/pin files; hashes match the source revision | FAIL; do not continue to runtime acceptance |
| Local Runtime | Container build/start result; effective remote user; Node/npm/Python versions; lifecycle result; smoke-test output | Container starts as configured and all required runtime checks succeed | FAIL; preserve logs and stop |
| Diagnostic Interface | Sanitized machine-readable runtime report; source commit SHA; configuration and dependency hashes; per-check status | Report is schema-valid, tied to the tested source revision, contains no secrets, and is complete | FAIL; diagnostic evidence is unusable |
| CI Evidence | JUnit XML; validation report; SHA-256 manifest; workflow/run identity; source commit SHA; artifact reference | Required CI jobs pass and every required artifact is present, non-empty, hash-verifiable, and revision-bound | REJECT acceptance |

## 3. Repository mapping and baseline assessment

The following observations were made from the public repository at the base commit above. They describe repository configuration, not a claim that a fresh local or production runtime was executed.

| Boundary | Existing implementation | Baseline assessment |
|---|---|---|
| Runtime Configuration | `.devcontainer/devcontainer.json` selects `mcr.microsoft.com/devcontainers/javascript-node:22` and `remoteUser: node`; `.github/workflows/governed-ci.yml` configures Node 22 and Python 3.12 | PARTIAL — versions are declared in multiple files; no single machine-readable runtime manifest is yet enforced |
| Dependency Integrity | `package-lock.json`; `requirements-ci.txt` exact pins; governed CI uses `npm ci` and pinned Python requirements | PARTIAL — Dev Container `postCreateCommand` currently uses `npm install`; no common lockfile hash manifest is validated across both install paths |
| Local Runtime | `.github/workflows/devcontainer-validation.yml` builds/starts the container, checks the `node` user, Node/npm, GitHub CLI, installed packages, Node smoke tests, and port 3000 | PARTIAL — workflow defines the checks, but a passing run for the candidate revision is required; the port check is an ephemeral HTTP smoke server, not an application health endpoint |
| Diagnostic Interface | Workflow emits build/runtime logs and container inspection files | NOT VERIFIED — no standardized, schema-versioned, sanitized runtime diagnostic report is currently established |
| CI Evidence | `governed-ci.yml` uploads JUnit and verification reports; Dev Container workflow uploads runtime logs | PARTIAL — artifact presence and job result must be checked for the candidate SHA; the Dev Container artifact does not yet provide one consolidated source-bound diagnostic/hash manifest |

### Baseline evidence locations

- `.devcontainer/devcontainer.json`
- `.github/workflows/devcontainer-validation.yml`
- `.github/workflows/governed-ci.yml`
- `requirements-ci.txt`
- `package-lock.json`
- `docs/ci-verification-contract.md`
- `scripts/ci_extra_checks.py`

## 4. Required implementation sequence

1. **Runtime manifest:** introduce one versioned machine-readable manifest for Node, Python, Dev Container image, remote user, and lifecycle/install commands. CI must compare workflow and Dev Container settings against it.
2. **Dependency integrity:** make the Dev Container lifecycle use `npm ci`; retain exact Python pins or adopt a fully hashed Python lock strategy. Generate SHA-256 values for the committed dependency manifests and verify them against the tested revision.
3. **Local runtime:** retain the current container build/start checks; validate effective runtime versions and lifecycle completion. Do not treat an ephemeral port smoke server as application health.
4. **Diagnostic interface:** add a deterministic CLI diagnostic that emits schema-versioned JSON containing only non-secret runtime facts, check outcomes, source commit SHA, and configuration/lockfile hashes. Missing source identity or required fields must fail.
5. **CI evidence:** publish JUnit XML, diagnostic JSON, validation report, and SHA-256 manifest as immutable workflow artifacts. Bind every report to `GITHUB_SHA`, workflow run ID, and run attempt.
6. **Independent acceptance:** verify the artifact download, hashes, source revision, required job conclusions, and acceptance policy independently of the workflow that generated them.
7. **Authorized release:** only after independent acceptance and an explicit environment-specific release authorization may deployment proceed.

## 5. Fail-closed state model

Allowed boundary states:

- `NOT_RUN`: no execution evidence exists.
- `PASS`: all required checks and evidence validations succeeded.
- `FAIL`: a check failed or evidence is contradictory.
- `NOT_VERIFIED`: evidence is unavailable, incomplete, stale, or cannot be independently checked.

Only five consecutive `PASS` boundary results may be submitted for independent acceptance. Any `FAIL` or `NOT_VERIFIED` blocks acceptance. CI success alone does not imply independent acceptance or deployment authorization.

## 6. Security and evidence requirements

- Keep `main` read-only for implementation; all changes belong on a feature branch.
- Use least-privilege CI permissions and pin third-party Actions to full commit SHAs.
- Do not print environment variables, tokens, credentials, or secret-bearing configuration in diagnostics.
- Hash the exact bytes of each evidence file; record the hash algorithm and relative artifact path.
- Record the source commit SHA, workflow run ID, and run attempt in the report.
- Never synthesize a PASS when a command, report, artifact, or hash is missing.
- Preserve failed-run evidence for diagnosis; do not overwrite previously archived evidence.

## 7. Deployment gate

No deployment target, environment name, release workflow, or environment-specific approval/credential contract was established during this repository inspection. Therefore deployment is **BLOCKED**, not implicitly authorized by a successful feature-branch commit or CI run.

Before deployment, the release owner must identify the target environment and service, provide the applicable deployment workflow/endpoint, and confirm the required environment protection and approval policy. No production deployment is part of this change.

## 8. Current decision

**Overall status: BLOCKED / NOT ACCEPTED.**

The repository already has useful CI and Dev Container checks, but the runtime manifest, strict Dev Container dependency installation, consolidated diagnostic interface, and source-bound evidence manifest remain implementation work. This contract records the acceptance boundary; it does not claim those missing controls have already been implemented or tested.
