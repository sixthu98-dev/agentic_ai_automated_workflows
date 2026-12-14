# Dev Container CLI npm dependency-lock scope

## Why the npm lock contains one package node

The installed npm package is the published artifact `@devcontainers/cli@0.91.0`, not the source repository's development environment.

The CLI source repository has build-time `dependencies` and `devDependencies` in its source `package.json`. Before the npm tarball is packed, its `build/patch-packagejson.js` script deletes both fields from the package manifest. The packaging script in the v0.91.0 source invokes that patch step before `npm pack`.

Source evidence:

- `package.json` packaging script: https://github.com/devcontainers/cli/blob/v0.91.0/package.json
- `build/patch-packagejson.js`: https://github.com/devcontainers/cli/blob/v0.91.0/build/patch-packagejson.js

Consequently, those source dependencies are not published runtime dependency edges of the npm tarball. The PR CI evidence confirms the published installation tree currently contains one package node:

`@devcontainers/cli@0.91.0`

The committed lockfile records that registry tarball URL and its SHA-512 integrity. It is therefore correct for the published package graph observed in the validation run to have one node. Adding source-build dependencies as fake runtime nodes would make the lockfile less accurate, not more secure.

## Required verification for future CLI updates

For every CLI version update:

1. Inspect the published npm package metadata and its package tarball, rather than assuming the source `package.json` is identical to the published manifest.
2. Regenerate the lock using the exact Node.js and npm versions in `runtime-manifest.json`.
3. Run `npm ci` from the committed lock and `npm ls --all --json`.
4. Confirm the installed graph and lockfile agree; every package node must have a registry-resolved tarball and SHA-512 integrity.
5. Commit the manifest and lockfile in the same PR and rerun the full Dev Container validation.

If a later published CLI package adds direct or transitive runtime dependencies, npm must generate those real dependency nodes and their integrity metadata. Do not invent or manually add package nodes that are not part of the published dependency graph.
