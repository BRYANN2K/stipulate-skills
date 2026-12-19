#!/usr/bin/env bash
# The repository's checks, run by Stip on every bot branch and usable by hand.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/build_skills.py --check >/dev/null
python3 scripts/validate_skills.py >/dev/null
python3 scripts/validate_extensions.py >/dev/null
out=$(python3 -m unittest discover -s tests -q 2>&1) || { echo "$out" | tail -n 60; exit 1; }
if command -v node >/dev/null 2>&1; then
  out=$(node --test tests/*.mjs 2>&1) || { echo "$out" | tail -n 40; exit 1; }
fi
if command -v go >/dev/null 2>&1; then
  (cd packages/cockpit && go vet ./... && go test ./... >/dev/null)
fi
echo "checks ok"
