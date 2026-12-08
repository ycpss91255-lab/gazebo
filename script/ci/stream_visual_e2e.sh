#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
capture=$(mktemp -d)
trap 'rm -rf "$capture"' EXIT
if [[ ! -v GZ_VIEWER_IMAGE && ! -v VIEWER_IMAGE && ! -v VIEWER_SRC ]]; then
  pinned=ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
  if docker pull "$pinned"; then
    export GZ_VIEWER_IMAGE="$pinned"
  else
    # The release is maintainer-owned. Use its source predecessor until it is published.
    git clone https://github.com/ycpss91255-lab/gazebo_web_viewer "$capture/viewer"
    git -C "$capture/viewer" checkout --detach 5b994317b005659349df84c5db9fbe5d7c243d53
    export VIEWER_SRC="$capture/viewer"
  fi
fi
GZ_VISUAL_ONLY=1 bash script/ci/record_pendulum.sh "$capture"
