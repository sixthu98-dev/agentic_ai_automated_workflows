# Dev Container supply-chain update policy

## Immutable inputs

The shared Codespaces environment must keep these inputs explicit and reviewable:

- The Node.js base image reference must include an OCI `sha256` digest.
- Every configured Dev Container Feature must use an exact semantic version and have a matching entry in `.devcontainer/devcontainer-lock.json` with a resolved digest and integrity value.
- The CI-only `@devcontainers/cli` package must use an exact version in `.github/tooling/devcontainer-cli/package.json`; `.github/tooling/devcontainer-cli/package-lock.json` must lock its complete transitive dependency graph with registry integrity hashes.
- Application dependencies continue to use `npm ci` and the committed root `package-lock.json`.

## Base image digest changes are review-only

No workflow, lifecycle script, scheduled task, or dependency automation may write a new base-image digest into `.devcontainer/devcontainer.json` or `runtime-manifest.json`.

A base-image digest change is accepted only through a reviewed pull request:

1. Identify the upstream image release and obtain the immutable digest from the official registry.
2. Update the image reference and runtime manifest together in the same feature branch.
3. Include the prior and proposed references, source/release information, and reason for the update in the PR description.
4. Run the Dev Container build, post-create lifecycle, default-user/privilege checks, Node runtime tests, port-forwarding smoke test, and evidence-integrity checks.
5. Require an independent human review of the digest provenance and the resulting changes before merge.
6. Merge only after the required CI checks and review have completed. Do not use automatic merge for base-image digest changes.

## Updating the CLI dependency lock

When intentionally updating `@devcontainers/cli`:

1. Change the exact version in the toolchain package manifest and `runtime-manifest.json` in one feature branch.
2. Regenerate the lock with npm, using the selected Node/npm toolchain version.
3. Review the complete transitive diff, including registry source URLs and each package's `integrity` field.
4. Install from the committed lock using `npm ci`; do not resolve dependencies afresh during normal validation.
5. Confirm the CLI version and run the full Dev Container validation workflow before requesting independent review.

The committed lock is the reproducible dependency authority. A CI-generated lock artifact is bootstrap evidence only and is not a substitute for committing and reviewing the lockfile.

## Permissions and automation

- Validation workflows use read-only repository permissions unless a separately reviewed requirement justifies a narrower write scope.
- Dependency automation may open update pull requests; it must not directly modify protected branches or auto-merge Dev Container base-image digest updates.
- Secrets, cloud credentials, and personal accessibility preferences do not belong in the shared Dev Container configuration.
