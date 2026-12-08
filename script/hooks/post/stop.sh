#!/usr/bin/env bash
set -euo pipefail

repo_root="${FILE_PATH:-$(pwd -P)}"
# shellcheck source=/dev/null
source "$repo_root/script/viewer_lifecycle.sh"
viewer_identity "$repo_root"
viewer_remove
