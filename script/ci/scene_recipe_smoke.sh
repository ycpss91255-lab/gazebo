#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
checkout=$PWD
scratch=$(mktemp -d)
image=""
cleanup() {
  if [[ -f compose.yaml && -f .env.generated && "$PWD" == "$scratch/"* ]]; then
    ./script/stop.sh || true
  fi
  if [[ -n "$image" ]]; then docker image rm "$image" >/dev/null || true; fi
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
  printf 'GZ_PARTITION=gazebo-recipe-%s-%s\nROS_DOMAIN_ID=%s\n' \
    "$$" "$layout" "$((RANDOM % 102))" >> .env.local
  if [[ -n "${GZ_RECIPE_IMAGE:-}" ]]; then
    image=$(./script/checkout_identity.sh show | sed -n 's/^image: *\(.*\):<stage>$/\1:headless/p')
    docker tag "$GZ_RECIPE_IMAGE" "$image"
  else
    ./script/build.sh -t headless
  fi
  ./script/run.sh -t headless -d
  timeout 60 just run scene example/worlds/pendulum.sdf --driver test/integration/recipe_driver.py |
    grep -F 'Scene recipe booted pendulum'
  ./script/stop.sh
  if [[ -n "$image" ]]; then docker image rm "$image" >/dev/null; image=""; fi
  echo "Scene recipe passed in $layout layout"
done
