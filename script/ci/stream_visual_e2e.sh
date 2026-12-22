#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
capture=$(mktemp -d)
trap 'rm -rf "$capture"' EXIT
pinned=ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc2@sha256:705cca7a2d1c27405423b491f6b3734f57d09e4985f7af904f1a3e01d278173d
if ! docker pull "$pinned"; then
  printf 'Could not pull pinned viewer image %s from GHCR. Check that the tag is published and accessible.\n' "$pinned" >&2
  exit 1
fi
if [[ ! -v GZ_VIEWER_IMAGE && ! -v VIEWER_IMAGE && ! -v VIEWER_SRC ]]; then
  export GZ_VIEWER_IMAGE="$pinned"
fi
GZ_VISUAL_ONLY=1 bash script/ci/record_pendulum.sh "$capture"
