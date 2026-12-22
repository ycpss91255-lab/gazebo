#!/usr/bin/env bash
set -eo pipefail
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$repo/script/network_identity.sh"
gazebo_require_network_identity
export PYTHONPATH="$repo/framework${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -B -m gz_devkit.run_scene "$@"
