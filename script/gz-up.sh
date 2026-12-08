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
  local hz="${GZ_WS_PUBLICATION_HZ:-120}"
  local maxc="${GZ_WS_MAX_CONNECTIONS:--1}"
  local auth=""

  _valid_port "${port}" || _die "GZ_WS_PORT='${port}' is not an integer 1..65535 without a leading zero"
  _valid_posint "${hz}" || _die "GZ_WS_PUBLICATION_HZ='${hz}' is not a positive integer"
  if [[ "$maxc" != -1 ]]; then
    _valid_posint "$maxc" || _die "GZ_WS_MAX_CONNECTIONS='$maxc' is not -1 or a positive integer"
    # Harmonic adds one to its connection count when receiving a message,
    # even though the sending socket was already counted at establishment.
    maxc=$((maxc + 1))
  fi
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
  local i
  for ((i = 0; i < ${#_out[@]}; i++)); do
    case "${_out[i]}" in
      --physics-engine) requested_engine="${_out[i+1]:?missing --physics-engine value}" ;;
      --physics-engine=*) requested_engine="${_out[i]#*=}" ;;
    esac
  done
  # Harmonic reports the effective library only at debug verbosity.
  if [[ -n "$requested_engine" ]]; then _out[1]=4; fi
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

_engine_name() {
  local name="${1##*/}"
  name="${name#lib}"
  printf '%s' "${name%%.so*}"
}

_capture_sim_boot() {
  local line
  while IFS= read -r line; do
    printf '%s\n' "$line"
    case "$line" in
      *Physics.cc:*) printf '%s\n' "$line" >> "$sim_log" ;;
      *'Serving world names on'*)
        printf '%s\n' "$line" >> "$sim_log"
        break
        ;;
    esac
  done
  exec cat
}

_verify_physics_engine() {
  local timeout="${GZ_WS_WAIT_TIMEOUT:-120}" start=$SECONDS
  local diagnostic library expected verified running
  _valid_posint "$timeout" || _die "GZ_WS_WAIT_TIMEOUT='$timeout' is not a positive integer"
  expected=$(_engine_name "$requested_engine")
  while :; do
    # Once the server exits, drain the final native messages before inspecting them.
    running=true
    if ! kill -0 "$SIM_PID" 2>/dev/null; then
      running=false
      wait "$SIM_LOG_PID" || true
    fi
    diagnostic=$(sed -E 's/\x1b\[[0-9;]*m//g' "$sim_log")
    if grep -Eq '\[Err\] \[Physics.cc:[0-9]+\].*(Failed to find plugin|Unable to load|No physics plugins|Failed to load a valid physics engine)' <<<"$diagnostic"; then
      _die "Requested physics engine '$requested_engine' could not be loaded by Gazebo"
    fi
    if [[ "$diagnostic" == *'Serving world names on'* ]]; then
      while IFS= read -r library; do
        [[ -n "$library" ]] || continue
        if [[ "$requested_engine" == /* ]]; then
          [[ "$(realpath -- "$library")" == "$(realpath -- "$requested_engine")" ]] ||
            _die "Requested physics engine '$requested_engine' but Gazebo loaded '$library'"
        else
          [[ "$(_engine_name "$library")" == "$expected" ]] ||
            _die "Requested physics engine '$requested_engine' but Gazebo loaded '$library'"
        fi
        verified="$library"
      done < <(sed -nE 's/.*\[Dbg\] \[Physics.cc:[0-9]+\] Loaded \[[^]]+\] from library \[([^]]+)\].*/\1/p' <<<"$diagnostic")
      if [[ -n "${verified:-}" ]]; then
        _log "Verified physics engine '$requested_engine' ($verified)"
        return
      fi
      break
    fi
    if [[ "$running" == false ]] || (( SECONDS - start >= timeout )); then break; fi
    sleep 0.1
  done
  _die "Requested physics engine '$requested_engine' was not confirmed by Gazebo"
}

PIDS=()
sim_log=""
shutdown_signal=TERM
_cleanup() {
  local status=$? pid child_status deadline=$((SECONDS + 3))
  for pid in "${PIDS[@]}"; do kill -s "$shutdown_signal" "$pid" 2>/dev/null || true; done
  for pid in "${PIDS[@]}"; do
    while kill -0 "$pid" 2>/dev/null; do
      if (( SECONDS >= deadline )); then
        kill -KILL "$pid" 2>/dev/null || true
        break
      fi
      sleep 0.1
    done
    child_status=0
    wait "$pid" 2>/dev/null || child_status=$?
    if [[ "$mode" == stream ]] && (( child_status != 0 )); then
      _log "child process $pid exited with status $child_status"
      if (( status == 0 )); then status=$child_status; fi
    fi
  done
  if [[ -n "${SIM_LOG_PID:-}" ]]; then
    kill -TERM "$SIM_LOG_PID" 2>/dev/null || true
    wait "$SIM_LOG_PID" 2>/dev/null || true
  fi
  if [[ -n "$sim_log" ]]; then rm -f -- "$sim_log"; fi
  exit "$status"
}

_shutdown() {
  shutdown_signal=$1
  trap '' TERM INT
  exit 0
}

_start_bridge() {
  [[ -n "${GZ_BRIDGE_CONFIG:-}" ]] || return 0
  [[ -r "${GZ_BRIDGE_CONFIG}" ]] || _die "GZ_BRIDGE_CONFIG not readable: ${GZ_BRIDGE_CONFIG}"
  local bridge_prefix bridge
  bridge_prefix=$(ros2 pkg prefix ros_gz_bridge) || _die "could not locate ros_gz_bridge"
  bridge="$bridge_prefix/lib/ros_gz_bridge/parameter_bridge"
  [[ -x "$bridge" ]] || _die "parameter_bridge not executable: $bridge"
  _log "ros_gz_bridge: ${GZ_BRIDGE_CONFIG}"
  "$bridge" --ros-args -p "config_file:=${GZ_BRIDGE_CONFIG}" &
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
  mode="${1:-}"
  local -a sim_args server
  local requested_engine="" sim_output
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

  local script_dir
  script_dir="$(dirname "${BASH_SOURCE[0]}")"
  if [[ -r "$script_dir/network_identity.sh" ]]; then
    source "$script_dir/network_identity.sh"
  else
    source /usr/local/lib/network_identity.sh
  fi
  gazebo_require_network_identity || return 1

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
  if [[ "$mode" == stream ]]; then
    set -m
    trap '_shutdown TERM' TERM
    trap '_shutdown INT' INT
  else
    trap 'exit 143' TERM INT
  fi

  server=(gz sim)
  if [[ "$mode" != gui ]]; then server+=(-s); fi
  _log "${server[*]} ${sim_args[*]}"
  if [[ -n "$requested_engine" ]]; then
    sim_log=$(mktemp)
    exec {sim_output}> >(_capture_sim_boot)
    SIM_LOG_PID=$!
    # The readiness message must arrive while the server is still running.
    stdbuf -oL -eL "${server[@]}" "${sim_args[@]}" >&"$sim_output" 2>&1 &
    SIM_PID=$!
    exec {sim_output}>&-
  else
    "${server[@]}" "${sim_args[@]}" &
    SIM_PID=$!
  fi
  PIDS+=("$SIM_PID")

  if [[ -n "$requested_engine" ]]; then _verify_physics_engine; fi
  if [[ -n "${GZ_UP_READY_FILE:-}" ]]; then touch -- "$GZ_UP_READY_FILE"; fi
  _start_bridge

  if [[ "${mode}" == "stream" ]]; then
    _wait_for_world
    _log "websocket server on port ${GZ_WS_PORT:-9002}"
    local schema_fix=/usr/local/lib/libgz-websocket-schema.so
    if [[ -r "$schema_fix" ]]; then
      LD_PRELOAD="$schema_fix:libgz-transport13.so.13${LD_PRELOAD:+:$LD_PRELOAD}" \
        gz launch -v "${GZ_VERBOSE:-3}" "${launch_file}" &
    else
      gz launch -v "${GZ_VERBOSE:-3}" "${launch_file}" &
    fi
    PIDS+=("$!")
  fi

  if (( ${#PIDS[@]} == 1 )); then
    wait "$SIM_PID"
  else
    _supervise
  fi
}

main "$@"
