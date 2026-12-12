# GitHub Actions Evidence Archive

This directory indexes the reorganized evidence package generated from `logs_131872779568.zip`.

## Package contents

The downloadable ZIP package contains:
- `00-manifest/archive-manifest.json` — source archive identity, original entry hashes, and organized-file mapping.
- `00-manifest/SHA256SUMS.txt` — SHA-256 checksums for the package payload.
- `01-workflow-runs/2026-12-11/runtime-integration-evidence/` — execution and runner-system logs.
- `02-verification/workos-sso/` — source-derived verification summary and evidence metadata.
- `03-artifacts/artifact-references.md` — the Actions artifact reference.
- `99-originals/` — byte-for-byte copies at the original archive paths.

## Integrity

- Source archive: `logs_131872779568.zip`
- Source archive SHA-256: `9dce3149523c0c9fdbdd0e54fc7418b85e0913b2b9a2db629e0467e25e77b6f5`
- Reorganized ZIP SHA-256: `3b3656719170cf9a81767147bb499da13858cd6045bbcf31cdc68ce8ab594343`
- Reorganized ZIP size: 26,667 bytes
- Package entries: 10

The ZIP itself is not attached in this repository commit because the connected GitHub file-write interface available for this operation accepts UTF-8 text files, not binary release assets. The checksum above identifies the exact locally generated ZIP; do not treat this documentation-only commit as a binary archive upload.

## Evidence boundary

The verification summary reports observations from the supplied logs only. The archive does not include the full test report or uploaded artifact contents and does not independently establish test-case outcomes, independent acceptance, or production runtime enforcement.
