#!/usr/bin/env bash
set -euo pipefail
gate="${1:?Pass the motion gate script}"
case "$gate" in
  script/ci/headless_smoke.sh)
    export GZ_HEADLESS_CLOCK_ONLY=1
    expected='Simulation clock did not advance'
    ;;
  script/ci/stream_visual_e2e.sh)
    expected='Canvas changed in only'
    ;;
  *) echo "Unknown motion gate: $gate" >&2; exit 2 ;;
esac
log=$(mktemp)
trap 'rm -f "$log"' EXIT
status=0
GZ_RUN=0 bash "$gate" >"$log" 2>&1 || status=$?
cat "$log"
if (( status != 1 )) || ! grep -Fq "$expected" "$log"; then
  echo "Expected $gate to exit 1 because the simulation was frozen, got $status" >&2
  exit 1
fi
echo "$gate rejected the frozen simulation"
