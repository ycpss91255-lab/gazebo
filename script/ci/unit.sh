#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
floor=$(<test/ci/pytest-baseline.txt)
collection=$(python3 -m pytest -q --collect-only test/ci)
count=$(grep -c '::' <<< "$collection") || true
if (( count < floor )); then
  printf 'Collected %s Python tests, expected at least %s\n' "$count" "$floor" >&2
  exit 1
fi
python3 -m pytest -q test/ci
