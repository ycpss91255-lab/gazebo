#!/usr/bin/env bash
# gz-up - launcher behind the gui / headless / stream stages.
#
# Usage:
#   gz-up gui                 gz sim (server + Qt client), needs X11
#   gz-up headless            gz sim -s (server only)
#   gz-up stream              gz sim -s + gz-launch WebsocketServer
#   gz-up render-launch       print the rendered websocket .gzlaunch and exit
#
# Environment (all optional):
#   GZ_WORLD                 world SDF path or Fuel/installed name   (empty.sdf)
#   GZ_RUN                   1 = start unpaused (-r), 0 = paused       (1)
#   GZ_VERBOSE               gz verbosity 0..4                         (3)
#   GZ_SIM_EXTRA_ARGS        extra args appended to `gz sim`, word-split
#   GZ_BRIDGE_CONFIG         ros_gz_bridge YAML; when set, a
#                            parameter_bridge runs next to the server
#   GZ_WS_PORT               websocket port                            (9002)
#   GZ_WS_PUBLICATION_HZ     max websocket publish rate                (60)
#   GZ_WS_MAX_CONNECTIONS    max simultaneous clients, -1 = unlimited  (-1)
#   GZ_WS_AUTH_KEY           if set, clients must `auth` with this key
#   GZ_WS_ADMIN_AUTH_KEY     if set, admin key (may also connect)
#   GZ_WS_WAIT_TIMEOUT       seconds to wait for the world before
#                            starting the websocket server             (120)
#
# The websocket server resolves mesh URIs (model://, file://) through
# GZ_SIM_RESOURCE_PATH, exactly like gz sim. A URDF's package://pkg/... is
# rewritten to model://pkg/..., so the directory CONTAINING `pkg` must be
# on GZ_SIM_RESOURCE_PATH or the browser gets `asset_not_found`.

set -euo pipefail

readonly SCRIPT_NAME="gz-up"
readonly LAUNCH_TMPL="${GZ_UP_LAUNCH_TMPL:-/etc/gazebo/websocket.gzlaunch.tmpl}"

_log() { printf '[%s] %s\n' "${SCRIPT_NAME}" "$*" >&2; }
_die() { _log "ERROR: $*"; exit 1; }

host_yaml_lib="$(dirname "${BASH_SOURCE[0]}")/host_yaml.sh"
[[ -r "$host_yaml_lib" ]] || host_yaml_lib=/usr/local/lib/host_yaml.sh
# shellcheck source=/dev/null
source "$host_yaml_lib"

_load_host_settings() {
  local settings key value
  if [[ -n "${GZ_HOST_CONFIG:-}" ]]; then
    settings=$(host_stream_settings "$GZ_HOST_CONFIG") || exit 1
  elif [[ -r /etc/gazebo/stream.env ]]; then
    settings=$(< /etc/gazebo/stream.env)
  else
    settings=$(host_stream_settings /etc/host.yaml) || exit 1
  fi
  while IFS='=' read -r key value; do
    case "$key" in
      GZ_WS_PORT|GZ_WS_PUBLICATION_HZ|GZ_WS_AUTH_KEY|GZ_PHYSICS_ENGINE)
        if [[ ! -v "$key" ]]; then printf -v "$key" '%s' "$value"; fi
        ;;
    esac
  done <<< "$settings"
}

_source_ros() {
  if [[ -n "${ROS_DISTRO:-}" && -r "/opt/ros/${ROS_DISTRO}/setup.bash" ]]; then
    # setup.bash reads unset variables; relax nounset only around it.
    set +u
    # shellcheck disable=SC1090
    source "/opt/ros/${ROS_DISTRO}/setup.bash"
    set -u
  fi
  command -v gz >/dev/null || _die "gz CLI not found (is ROS_DISTRO set and ros-${ROS_DISTRO:-?}-gz-*-vendor installed?)"
}

render_launch() {
  local port="${GZ_WS_PORT:-9002}"
  local hz="${GZ_WS_PUBLICATION_HZ:-60}"
  local maxc="${GZ_WS_MAX_CONNECTIONS:--1}"
  local auth=""

  _valid_port "${port}" || _die "GZ_WS_PORT='${port}' is not an integer 1..65535 without a leading zero"
  _valid_posint "${hz}" || _die "GZ_WS_PUBLICATION_HZ='${hz}' is not a positive integer"
  [[ "${maxc}" == "-1" ]] || _valid_posint "${maxc}" \
    || _die "GZ_WS_MAX_CONNECTIONS='${maxc}' is not -1 or a positive integer"
  if [[ -n "${GZ_WS_AUTH_KEY:-}" ]]; then
    _valid_key "${GZ_WS_AUTH_KEY}" || _die "GZ_WS_AUTH_KEY must match [A-Za-z0-9._~-]{1,256}"
    auth+="    <authorization_key>${GZ_WS_AUTH_KEY}</authorization_key>"$'\n'
  fi
  if [[ -n "${GZ_WS_ADMIN_AUTH_KEY:-}" ]]; then
    _valid_key "${GZ_WS_ADMIN_AUTH_KEY}" || _die "GZ_WS_ADMIN_AUTH_KEY must match [A-Za-z0-9._~-]{1,256}"
    auth+="    <admin_authorization_key>${GZ_WS_ADMIN_AUTH_KEY}</admin_authorization_key>"$'\n'
  fi
  [[ -r "${LAUNCH_TMPL}" ]] || _die "launch template not readable: ${LAUNCH_TMPL}"

  local line
  while IFS= read -r line || [[ -n "${line}" ]]; do
    if [[ "${line}" == "@@AUTH@@"* ]]; then
      printf '%s' "${auth}"
      line="${line#@@AUTH@@}"
    fi
    line="${line//@@PORT@@/${port}}"
    line="${line//@@PUBLICATION_HZ@@/${hz}}"
    line="${line//@@MAX_CONNECTIONS@@/${maxc}}"
    printf '%s\n' "${line}"
  done < "${LAUNCH_TMPL}"
}

_sim_args() {
  local -n _out="$1"
  local world="${GZ_WORLD:-empty.sdf}"
  local verbose="${GZ_VERBOSE:-3}"
  [[ "${verbose}" =~ ^[0-4]$ ]] || _die "GZ_VERBOSE='${verbose}' is not 0..4"
  _out=(-v "${verbose}")
  case "${GZ_RUN:-1}" in
    1) _out+=(-r) ;;
    0) ;;
    *) _die "GZ_RUN='${GZ_RUN}' is not 0 or 1" ;;
  esac
  if [[ -n "${GZ_SIM_EXTRA_ARGS:-}" ]]; then
    local -a extra
    read -r -a extra <<< "${GZ_SIM_EXTRA_ARGS}"
    _out+=("${extra[@]}")
  fi
  if [[ -n "${GZ_PHYSICS_ENGINE:-}" ]]; then
    _valid_engine "$GZ_PHYSICS_ENGINE" || _die "invalid GZ_PHYSICS_ENGINE"
    case "$GZ_PHYSICS_ENGINE" in
      dart) _out+=(--physics-engine gz-physics-dartsim-plugin) ;;
      bullet|bullet-featherstone)
        _out+=(--physics-engine "gz-physics-${GZ_PHYSICS_ENGINE}-plugin") ;;
      *) _out+=(--physics-engine "$GZ_PHYSICS_ENGINE") ;;
    esac
  fi
  if [[ "$world" != /* && ! -e "$world" && -n "${MODEL_PATH:-}" ]]; then
    local -a model_roots
    local root
    IFS=: read -r -a model_roots <<< "$MODEL_PATH"
    for root in "${model_roots[@]}"; do
      if [[ -n "$root" && -f "$root/$world" ]]; then
        world="$root/$world"
        break
      fi
    done
  fi
  _out+=("${world}")
}

# Wait until some world serves its scene, i.e. the server finished loading.
_wait_for_world() {
  local timeout="${GZ_WS_WAIT_TIMEOUT:-120}" waited=0
  _valid_posint "${timeout}" || _die "GZ_WS_WAIT_TIMEOUT='${timeout}' is not a positive integer"
  until gz service -l 2>/dev/null | grep -qE '^/world/[^/]+/scene/info$'; do
    kill -0 "${SIM_PID}" 2>/dev/null || _die "gz sim exited before the world came up"
    (( waited >= timeout )) && _die "world did not come up within ${timeout}s"
    sleep 1
    waited=$(( waited + 1 ))
  done
}

PIDS=()
_cleanup() {
  local pid
  for pid in "${PIDS[@]}"; do kill -TERM "${pid}" 2>/dev/null || true; done
  wait 2>/dev/null || true
}

_start_bridge() {
  [[ -n "${GZ_BRIDGE_CONFIG:-}" ]] || return 0
  [[ -r "${GZ_BRIDGE_CONFIG}" ]] || _die "GZ_BRIDGE_CONFIG not readable: ${GZ_BRIDGE_CONFIG}"
  _log "ros_gz_bridge: ${GZ_BRIDGE_CONFIG}"
  ros2 run ros_gz_bridge parameter_bridge --ros-args -p "config_file:=${GZ_BRIDGE_CONFIG}" &
  PIDS+=("$!")
}

# Run the supervised set; when any child exits, stop the rest and return
# its status so the container's restart policy sees the failure.
_supervise() {
  local status=0
  wait -n "${PIDS[@]}" || status=$?
  _log "a child process exited (status ${status}); stopping the rest"
  return "${status}"
}

main() {
  local mode="${1:-}"
  local -a sim_args
  _load_host_settings

  case "${mode}" in
    render-launch)
      render_launch
      return 0
      ;;
    gui|headless|stream) ;;
    *)
      sed -n '2,10p' "$0" >&2
      _die "unknown mode '${mode}'"
      ;;
  esac

  # Validate the websocket config before spending time loading a world.
  local launch_file=""
  if [[ "${mode}" == "stream" ]]; then
    local dir="${XDG_RUNTIME_DIR:-/tmp}/gz-up"
    mkdir -p "${dir}"
    launch_file="${dir}/websocket.gzlaunch"
    render_launch > "${launch_file}"
  fi

  _source_ros
  _sim_args sim_args
  trap _cleanup EXIT
  trap 'exit 143' TERM INT

  if [[ "${mode}" == "gui" ]]; then
    _log "gz sim ${sim_args[*]}"
    gz sim "${sim_args[@]}" &
  else
    _log "gz sim -s ${sim_args[*]}"
    gz sim -s "${sim_args[@]}" &
  fi
  SIM_PID=$!
  PIDS+=("${SIM_PID}")

  _start_bridge

  if [[ "${mode}" == "stream" ]]; then
    _wait_for_world
    _log "websocket server on port ${GZ_WS_PORT:-9002}"
    local schema_fix=/usr/local/lib/libgz-websocket-schema.so
    if [[ -r "$schema_fix" ]]; then
      LD_PRELOAD="$schema_fix${LD_PRELOAD:+:$LD_PRELOAD}" \
        gz launch -v "${GZ_VERBOSE:-3}" "${launch_file}" &
    else
      gz launch -v "${GZ_VERBOSE:-3}" "${launch_file}" &
    fi
    PIDS+=("$!")
  fi

  _supervise
}

main "$@"
