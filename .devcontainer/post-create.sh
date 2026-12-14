#!/usr/bin/env bash
set -euo pipefail

npm ci --no-audit --no-fund
printf 'PASS\n' > /tmp/devcontainer-post-create.status
