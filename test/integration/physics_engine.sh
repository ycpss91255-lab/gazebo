#!/usr/bin/env bash
# Run inside a sourced Harmonic container at the repo root.
set -euo pipefail
export GZ_PARTITION="gazebo-physics-test-$$-${RANDOM}"
log=$(mktemp)
trap 'rm -f "$log"' EXIT
export GZ_WORLD=example/worlds/pendulum.sdf GZ_VERBOSE=0
for entry in launcher driver; do
  if [[ "$entry" == launcher ]]; then
    command=(bash script/gz-up.sh headless)
  else
    command=(bash script/run_scene.sh "$GZ_WORLD")
  fi
  status=0
  GZ_PHYSICS_ENGINE=gz-physics-r3-nonexistent-plugin timeout 12 "${command[@]}" >"$log" 2>&1 || status=$?
  if [[ "$status" != 1 ]] || ! grep -Fq "Requested physics engine 'gz-physics-r3-nonexistent-plugin'" "$log"; then
    cat "$log" >&2
    echo "$entry: expected physics validation exit 1, got $status" >&2
    exit 1
  fi
  echo "$entry rejected the missing engine"
done
GZ_PHYSICS_ENGINE=dart GZ_SIM_EXTRA_ARGS='--iterations 10' timeout 15 \
  bash script/gz-up.sh headless >"$log" 2>&1 || { cat "$log" >&2; exit 1; }
grep -F 'Verified physics engine' "$log"
# A running scene must confirm its engine before calling the driver's setup.
GZ_PHYSICS_ENGINE=dart timeout 12 bash script/run_scene.sh "$GZ_WORLD" \
  --driver test/integration/recipe_driver.py >"$log" 2>&1 || { cat "$log" >&2; exit 1; }
grep -F 'Scene recipe booted pendulum' "$log"
