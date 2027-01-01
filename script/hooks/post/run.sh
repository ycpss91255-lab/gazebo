#!/usr/bin/env bash
set -euo pipefail

target=devel detach=0
while (( $# )); do
  case "$1" in
    -t|--target) target="$2"; shift 2 ;;
    --target=*) target="${1#--target=}"; shift ;;
    -d|--detach) detach=1; shift ;;
    -C|--chdir|--gui|--lang) shift 2 ;;
    -s|--setup|--gui=*|--no-x11-cookie|--build|--no-rm|--dry-run|    -v|--verbose|-vv|--very-verbose) shift ;;
    *) exit 0 ;; # A custom container command.
  esac
done
[[ "$target" == stream && "$detach" == 1 ]] || exit 0
[[ ${GZ_SKIP_STREAM_POST_RUN:-0} != 1 ]] || exit 0

repo_root="${FILE_PATH:-$(pwd -P)}"
# shellcheck source=/dev/null
source "$repo_root/script/viewer_lifecycle.sh"
# shellcheck source=/dev/null
source "$repo_root/script/host_yaml.sh"
# Initialized by viewer_identity from the generated Compose environment.
project_name='' user_name='' viewer_name=''
viewer_identity "$repo_root"

host_yaml="$repo_root/config/host.yaml"
host=$(resolve_public_ip "$host_yaml")
serve=$(resolve_port "$host_yaml" serve)
settings=$(host_stream_settings "$host_yaml")
port='' auth=''
while IFS='=' read -r key value; do
  case "$key" in
    GZ_WS_PORT) port="$value" ;;
    GZ_WS_AUTH_KEY) auth="$value" ;;
  esac
done <<< "$settings"

mounts=()
network=
if [[ ${POST_RUN_DRYRUN:-0} == 1 ]]; then
  sim="${project_name}-stream-1"
  port="${GZ_WS_PORT-$port}"
  auth="${GZ_WS_AUTH_KEY-$auth}"
  serve="${SERVE_PORT-$serve}"
else
  sim=$(docker ps -q --filter "label=com.docker.compose.project=$project_name" \
    --filter label=com.docker.compose.service=stream \
    --filter label=com.docker.compose.oneoff=False)
  [[ -n "$sim" && "$sim" != *$'\n'* ]] || {
    printf '[gazebo] Expected one running stream container for %s\n' "$project_name" >&2
    exit 1
  }
  sim_env=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$sim")
  while IFS='=' read -r key value; do
    case "$key" in
      GZ_WS_PORT) port="$value" ;;
      GZ_WS_AUTH_KEY) auth="$value" ;;
      SERVE_PORT) serve="$value" ;;
      ROS_AUTOMATIC_DISCOVERY_RANGE) if [[ "$value" == SUBNET ]]; then network=host; fi ;;
    esac
  done <<< "$sim_env"
fi

if [[ -f "$host_yaml" ]]; then
  viewer_docker cp "$host_yaml" "$sim:/etc/host.yaml"
  stream_env=$(mktemp)
  trap 'rm -f -- "$stream_env"' EXIT
  printf '%s\n' "$settings" > "$stream_env"
  if [[ ${POST_RUN_DRYRUN:-0} == 1 ]]; then
    viewer_docker cp "$stream_env" "$sim:/etc/gazebo/stream.env"
  else
    docker cp "$stream_env" "$sim:/tmp/gazebo-host-settings"
    docker exec -u root "$sim" bash -euc '
      install -m 0640 -o "$1" -g "$2" /tmp/gazebo-host-settings /etc/gazebo/stream.env
      rm -f /tmp/gazebo-host-settings
    ' bash "$user_name" "$(docker exec "$sim" id -gn)"
  fi
  mounts=(-v "$host_yaml:/etc/host.yaml:ro")
fi

pinned_image=ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3@sha256:f73f48d9489003d593645c181a9ae632bdb3f67f4d3b7710b7da7e5a75aedba0
image="${GZ_VIEWER_IMAGE:-$pinned_image}"
if [[ ${POST_RUN_DRYRUN:-0} == 1 ]] || ! docker image inspect "$image" >/dev/null 2>&1; then
  if ! viewer_docker pull "$image"; then
    printf '[gazebo] Could not pull viewer image %s (pinned image: %s). Set GZ_VIEWER_IMAGE to an available viewer image.\n' \
      "$image" "$pinned_image" >&2
    if ! viewer_docker rm -f "$sim" >/dev/null; then
      printf '[gazebo] Could not remove stream container %s after the failed pull.\n' "$sim" >&2
    fi
    exit 1
  fi
fi
viewer_remove
viewer_docker run --rm -d --network="${network:-container:$sim}" --name "$viewer_name" \
  --label "org.gazebo.viewer.project=$project_name" "${mounts[@]}" \
  -e "GZ_WS_HOST=${host:-127.0.0.1}" -e "GZ_WS_PORT=${port:-9002}" \
  -e "GZ_WS_AUTH_KEY=$auth" -e "SERVE_PORT=${serve:-5173}" "$image"
