#!/usr/bin/env bash
# Create persistent bind sources before the Docker daemon can create them.
set -euo pipefail

repo_root="${FILE_PATH:-$(cd "$(dirname "$0")/.." && pwd -P)}"
env_generated="$repo_root/.env.generated"
if [[ ! -f "$env_generated" ]]; then
  "$repo_root/script/setup.sh" apply
fi
workspace=$(sed -n 's/^WS_PATH=//p' "$env_generated")
: "${workspace:?WS_PATH is missing from .env.generated}"
dirs=("$workspace"/gz-sim/{fuel,gui,log} "$workspace/ros/log")
mkdir -p -- "${dirs[@]}"
for dir in "${dirs[@]}"; do
  if [[ $(stat -c '%u' -- "$dir") != "$(id -u)" || ! -w "$dir" ]]; then
    printf '[init_gazebo_dirs] ERROR: make this directory writable and owned by UID %s: %s\n' "$(id -u)" "$dir" >&2
    exit 1
  fi
done
if [[ ${1:-} != --quiet ]]; then
  printf '%s\n' "${dirs[@]}"
fi
