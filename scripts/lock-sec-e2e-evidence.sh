#!/usr/bin/env bash
# Preserve failed M1 evidence before any rerun. Never mutate source evidence.
set -euo pipefail
source_dir="${1:?usage: lock-sec-e2e-evidence.sh EVIDENCE_DIR [LOCK_ROOT]}"
lock_root="${2:-artifacts/locked-evidence}"
[[ -d "$source_dir" ]] || { echo "evidence directory missing" >&2; exit 2; }
mkdir -p "$lock_root"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$lock_root/m1-evidence-$stamp"
mkdir -m 0700 "$target"
cp -a --no-preserve=mode,ownership "$source_dir/." "$target/"
(
  cd "$target"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS
  chmod -R a-w .
)
printf '%s\n' "$target"
