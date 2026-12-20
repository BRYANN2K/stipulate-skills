#!/usr/bin/env bash
# The fast repository check Stip runs on every bot attempt: the generated copies, the Stip 3 engine tests and
# the cockpit. The full suite (scripts/check.sh) still runs in CI on every pull request before a merge.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/build_skills.py --check >/dev/null
python3 scripts/validate_skills.py >/dev/null
out=$(python3 -m unittest tests/test_stip3_*.py -q 2>&1) || { echo "$out" | tail -n 60; exit 1; }
if command -v go >/dev/null 2>&1; then
  (cd packages/cockpit && go vet ./... && go test ./... >/dev/null)
fi
echo "fast checks ok"
