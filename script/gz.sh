#!/usr/bin/env bash
set -eu

if [[ ${1:-} == sim && ${GALLIUM_DRIVER:-} == d3d12 ]]; then
  export LD_PRELOAD="libd3d12core.so${LD_PRELOAD:+:$LD_PRELOAD}"
fi

exec "${BASH_SOURCE[0]}.vendor" "$@"
