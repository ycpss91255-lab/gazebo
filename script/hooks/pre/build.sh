#!/usr/bin/env bash
set -euo pipefail
repo_root="${FILE_PATH:-$(pwd -P)}"
exec bash "${repo_root}/script/checkout_identity.sh" guard build "${repo_root}"
