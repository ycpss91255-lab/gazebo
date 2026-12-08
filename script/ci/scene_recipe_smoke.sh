#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
checkout=$PWD
scratch=$(mktemp -d)
image=""
cleanup() {
  local directory reservation
  if [[ -f compose.yaml && -f .env.generated && "$PWD" == "$scratch/"* ]]; then
    ./script/stop.sh || true
  fi
  if [[ -n "$image" ]]; then docker image rm "$image" >/dev/null || true; fi
  for directory in "${GZ_ROS_DOMAIN_RUNTIME_DIR:-/tmp}" "${GZ_ROS_DOMAIN_STATE_DIR:-/var/tmp}"; do
    for reservation in "$directory"/gazebo-ros-domain-*; do
      if [[ "$(readlink -- "$reservation")" == "$scratch/"* ]]; then rm -- "$reservation"; fi
    done
  done
  rm -rf -- "$scratch"
}
trap cleanup EXIT
for layout in repo-root workspace-src; do
  workspace="$scratch/$layout"
  repo=$workspace
  if [[ "$layout" == workspace-src ]]; then repo="$workspace/src/gazebo"; fi
  mkdir -p -- "$repo"
  git -C "$checkout" ls-files -z | tar --null -C "$checkout" -cf - -T - | tar -C "$repo" -xf -
  cd -- "$repo"
  ./script/checkout_identity.sh isolate
  sed -i '0,/^source = "\${WS_PATH}"$/s|^source = "\${WS_PATH}"$|source = "'"$workspace"'"|' setup.toml
  ./script/setup.sh apply
  if [[ -n "${GZ_RECIPE_IMAGE:-}" ]]; then
    image=$(./script/checkout_identity.sh show | sed -n 's/^image: *\(.*\):<stage>$/\1:headless/p')
    docker tag "$GZ_RECIPE_IMAGE" "$image"
  else
    ./script/build.sh -t headless
  fi
  rm -- .env.local
  ./script/run.sh -t headless -d
  timeout 60 just run scene example/worlds/pendulum.sdf --driver test/integration/recipe_driver.py |
    grep -F 'Scene recipe booted pendulum'
  ./script/stop.sh
  if [[ -n "$image" ]]; then docker image rm "$image" >/dev/null; image=""; fi
  echo "Scene recipe passed in $layout layout"
done
