#!/usr/bin/env bash
set -euo pipefail

# Normalize the equals form before delegating to the pinned base wrapper.
repo_root=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." && pwd -P)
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
exec "$repo_root/.base/dist/script/docker/wrapper/run.sh" -C "$repo_root" "${args[@]}" "$@"
