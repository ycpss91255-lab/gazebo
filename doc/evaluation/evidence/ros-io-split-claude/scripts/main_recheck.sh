#!/usr/bin/env bash
# Usage: main_recheck.sh <headless-image> <repo-unpatched> <repo-patched>
# Re-checks script/run_scene.sh on main (after #58) against the ROS-free
# headless image: (1) unpatched, no ROS env; (2) unpatched with the
# network-identity env set; (3) with the run_scene.sh.diff guard + env.
set -uo pipefail
image=$1 plain=$2 patched=$3
ident=(-e ROS_DOMAIN_ID=7 -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST)
run() { local label=$1 repo=$2; shift 2
  local name="r19-claude-recheck-$$-$RANDOM"
  echo "== $label"
  docker run --rm --init --network host --label owner=claude-r19-eval --name "$name" \
    -e "GZ_PARTITION=$name" "$@" -v "$repo:/repo:ro" -w /repo "$image" \
    bash -c 'timeout 60 bash script/run_scene.sh example/worlds/pendulum.sdf --driver test/integration/visibility_driver.py 2>&1 |
             sed "s/\x1b\[[0-9;]*m//g" | grep -vE "^\[(Msg|Dbg|Wrn)\]" | tail -3; echo "rc=${PIPESTATUS[0]}"'
}
run "unpatched run_scene.sh, no ROS_DOMAIN_ID" "$plain"
run "unpatched run_scene.sh, identity env set" "$plain" "${ident[@]}"
run "guarded run_scene.sh, identity env set" "$patched" "${ident[@]}"
