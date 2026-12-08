#!/usr/bin/env bash
# Usage: unit_suite.sh <image> <tag>
# R19_EXTRA_ENV (optional, word-split) adds docker run flags, e.g. the
# ROS_DOMAIN_ID / ROS_AUTOMATIC_DISCOVERY_RANGE that main (after #58) requires.
# Runs script/ci/unit.sh (pytest test/ci) in <image> on an unmodified,
# writable copy of the repo, after adding the same pytest packages the
# devel-test stage installs.
set -uo pipefail
image=$1 tag=$2
copy="$HOME/r19-eval-claude/unit-$tag"
rm -rf "$copy"; cp -a "$HOME/r19-eval-claude/repo" "$copy"
name="r19-claude-unit-$tag-$$"
docker run -d --init --network host --label owner=claude-r19-eval --name "$name" ${R19_EXTRA_ENV:-} \
  -e "GZ_PARTITION=$name" -v "$copy:/repo" -w /repo "$image" >/dev/null
trap 'docker rm -f "$name" >/dev/null 2>&1; rm -rf "$copy"' EXIT
docker exec -u root "$name" bash -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends python3-pytest python3-pytest-cov >/dev/null 2>&1; echo "pytest $(python3 -m pytest --version 2>&1)"'
s=$SECONDS
docker exec "$name" bash -c 'bash script/ci/unit.sh 2>&1 | tail -25'
echo "== unit.sh rc=$? elapsed=$((SECONDS - s))s"
