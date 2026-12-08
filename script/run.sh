#!/usr/bin/env bash
set -euo pipefail

# Normalize the equals form before delegating to the pinned base wrapper.
script_dir=$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")
base_wrapper="$script_dir/../.base/dist/script/docker/wrapper/run.sh"
if [[ ! -x "$base_wrapper" ]]; then
  # The tooling image installs the base wrapper beside the linted scripts.
  base_wrapper="$script_dir/wrapper/run.sh"
fi

# Like base, use the invocation path to locate the checkout through symlinks.
repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
if [[ ! -d "$repo_root/.base" && -d "$repo_root/../.base" ]]; then
  repo_root=$(dirname -- "$repo_root")
fi
args=()
while (( $# )); do
  case "$1" in
    --target=*) args+=(--target "${1#--target=}"); shift ;;
    -t|--target|-C|--chdir|--gui|--lang)
      if (( $# < 2 )); then break; fi
      args+=("$1" "$2")
      shift 2
      ;;
    -h|--help|-d|--detach|-s|--setup|--gui=*|--no-x11-cookie|--build|--no-rm|\
    --dry-run|-v|--verbose|-vv|--very-verbose)
      args+=("$1")
      shift
      ;;
    *) break ;; # Preserve the workload command and its arguments.
  esac
done
exec "$base_wrapper" -C "$repo_root" "${args[@]}" "$@"
