#!/usr/bin/env bash
#
# Fails if any tracked npm lockfile or .npmrc points at a registry other than the public one.
#
# Lockfile "resolved" URLs are recorded from whatever registry the author's npm was configured
# with. A lockfile generated behind a private mirror (e.g. an internal npm proxy) is unusable
# for anyone outside that network: `npm ci` fetches those exact URLs and times out.
#
# Keep lockfiles on https://registry.npmjs.org/. If you install through a private mirror, that
# still works: npm's default `replace-registry-host=npmjs` rewrites registry.npmjs.org URLs to
# your configured registry at fetch time. Only new entries written while the mirror is the
# configured registry pick up its host, so run this check (or fix with the sed below) before
# committing.
#
#   sed -i.bak -E 's#"resolved": "https://<mirror-host>/#"resolved": "https://registry.npmjs.org/#' package-lock.json
#
# Usage: .github/scripts/check-npm-registry.sh   (from anywhere inside the repo)

set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

public='https://registry.npmjs.org/'
status=0

while IFS= read -r lock; do
  # Every "resolved" URL must be on the public registry. (git+/file: deps would also be
  # flagged; none are expected in this repo.)
  bad=$(grep -nE '"resolved": "' "$lock" | grep -vF "\"resolved\": \"$public" || true)
  if [[ -n "$bad" ]]; then
    count=$(printf '%s\n' "$bad" | wc -l | tr -d ' ')
    echo "::error file=$lock::$count resolved URL(s) not on $public"
    printf '%s\n' "$bad" | head -5 | sed "s|^|  $lock:|"
    status=1
  fi
done < <(git ls-files '*package-lock.json' 'package-lock.json' '*npm-shrinkwrap.json')

while IFS= read -r rc; do
  bad=$(grep -nE '^[[:space:]]*([^#;].*)?registry[[:space:]]*=' "$rc" | grep -vF "$public" || true)
  if [[ -n "$bad" ]]; then
    echo "::error file=$rc::.npmrc sets a non-public registry"
    printf '%s\n' "$bad" | sed "s|^|  $rc:|"
    status=1
  fi
done < <(git ls-files '*.npmrc' '.npmrc')

if [[ $status -eq 0 ]]; then
  echo "npm registry check passed: all lockfiles resolve against $public"
fi
exit $status
