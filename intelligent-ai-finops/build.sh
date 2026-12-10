#!/usr/bin/env bash
# Bundle-owned frontend build. The optional deploy helper can reuse existing output.
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${FINOPS_SKIP_FRONTEND_BUILD:-0}" != "1" ]]; then
  npm ci
  npm run build
fi
if [[ ! -s dist/index.html ]]; then
  echo "ERROR: frontend build did not produce dist/index.html." >&2
  exit 1
fi
