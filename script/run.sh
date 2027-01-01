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
docker() (
  if [[ ${1:-} == compose && ${2:-} == -p && ${4:-} == -f && ${5:-} == "$FILE_PATH/compose.yaml" ]]; then
    set -eo pipefail
    source "$FILE_PATH/script/host_yaml.sh"
    host_yaml="$FILE_PATH/config/host.yaml"
    ws=$(resolve_port "$host_yaml" ws)
    serve=$(resolve_port "$host_yaml" serve)
    overlay=$(mktemp)
    trap 'rm -f "$overlay"' EXIT
    command docker "${@:1:5}" --env-file "$FILE_PATH/.env.generated" --profile '*' config --format json |
      python3 "$FILE_PATH/script/compose_network.py" "${ws:-9002}" "${serve:-5173}" > "$overlay"
    command docker "${@:1:5}" -f "$overlay" "${@:6}"
  else
    command docker "$@"
  fi
)
export -f docker
exec "$base_wrapper" -C "$repo_root" "${args[@]}" "$@"
