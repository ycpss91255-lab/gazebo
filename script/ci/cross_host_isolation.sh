#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s HOST_A HOST_B [REMOTE_CHECKOUT]\n' "${0##*/}"
  printf 'Run three default/opt-in pairs. REMOTE_CHECKOUT defaults to gazebo_ws_jobs/gazebo-cross-host relative to each SSH login directory.\n'
  printf 'Set GZ_INJECTION=1 to test relay injection in both directions instead.\n'
  printf 'Set GZ_ISOLATION_SSH to use a site-specific SSH wrapper.\n'
  printf 'Set GZ_CI_OWNER and GZ_HEADLESS_IMAGE to override gazebo-cross-host and gzws/gazebo-cross-host:headless respectively.\n'
}

owner=${GZ_CI_OWNER:-gazebo-cross-host}
image=${GZ_HEADLESS_IMAGE:-gzws/gazebo-cross-host:headless}
if [[ ! "$owner" =~ ^[[:alnum:]_.-]+$ || ! "$image" =~ ^[[:alnum:]_./:@-]+$ ]]; then
  printf 'Use a simple Docker owner label and image reference without shell metacharacters.\n' >&2
  exit 2
fi

if [[ ${1:-} != --remote ]]; then
  if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    usage
    exit 0
  fi
  if (( $# < 2 || $# > 3 )) || [[ $1 == "$2" || $1 == -* || $2 == -* ]]; then
    usage >&2
    exit 2
  fi
  hosts=("$1" "$2")
  checkout=${3:-gazebo_ws_jobs/gazebo-cross-host}
  if [[ ! "$checkout" =~ ^[[:alnum:]_./-]+$ ]]; then
    printf 'Use a home-relative or absolute checkout path with no shell metacharacters.\n' >&2
    exit 2
  fi
  helpers=
  for key in CONFIG_GEN_IMAGE TOML_BRIDGE_IMAGE; do
    [[ -n ${!key:-} ]] || continue
    if [[ ! ${!key} =~ ^[[:alnum:]_./:@-]+$ ]]; then
      printf 'Invalid image reference for %s\n' "$key" >&2
      exit 2
    fi
    helpers+=" $key='${!key}'"
  done
  remote() {
    "${GZ_ISOLATION_SSH:-ssh}" -o BatchMode=yes "${hosts[$1]}" \
      "cd -- '$checkout' && GZ_CI_OWNER='$owner' GZ_HEADLESS_IMAGE='$image'$helpers ./script/ci/cross_host_isolation.sh --remote" "${@:2}"
  }
  path_a=$(remote 0 path)
  path_b=$(remote 1 path)
  [[ "$path_a" == "$path_b" ]] || { printf 'Checkout paths differ\n' >&2; exit 1; }
  printf 'Both hosts resolved the same physical checkout path\n'
  for i in 0 1; do remote "$i" preflight; done
  lan_a=$(remote 0 lan-ip)
  lan_b=$(remote 1 lan-ip)
  [[ "$lan_a" =~ ^[0-9.]+$ && "$lan_b" =~ ^[0-9.]+$ && "$lan_a" != "$lan_b" ]]
  lan=("$lan_a" "$lan_b")
  cleanup() {
    local status=$? i
    for i in 0 1; do remote "$i" cleanup || status=1; done
    exit "$status"
  }
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  if [[ ${GZ_INJECTION:-0} == 1 ]]; then
    status=0
    for i in 0 1; do
      peer=$((1 - i))
      for mode in default opt-in; do
        partition="gazebo-relay-$i-$mode-$$-$RANDOM"
        remote "$i" start "$mode" "$i" "$partition" "${lan[i]}" "${lan[peer]}"
        remote "$i" listen "$mode"
        remote "$peer" publish "$mode" "$partition" "${lan[peer]}" "${lan[i]}"
        remote "$i" counts "$mode" || status=1
      done
      remote "$i" cleanup
    done
    exit "$status"
  fi

  for run in 1 2 3; do
    for mode in default opt-in; do
      partition="gazebo-cross-host-$run-$mode-$$"
      printf 'Run %s %s\n' "$run" "$mode"
      for i in 0 1; do
        printf '%s %s: isolate, run headless, exec gz-up headless, publish /cmd_vel\n' "${hosts[i]}" "$mode"
      done
      remote 0 start "$mode" 0 "$partition" "${lan[0]}" "${lan[1]}" &
      first=$!
      remote 1 start "$mode" 1 "$partition" "${lan[1]}" "${lan[0]}" &
      second=$!
      status=0
      wait "$first" || status=1
      wait "$second" || status=1
      (( status == 0 )) || exit "$status"
      status=0
      remote 0 probe "$mode" 0 &
      first=$!
      remote 1 probe "$mode" 1 &
      second=$!
      wait "$first" || status=1
      wait "$second" || status=1
      (( status == 0 )) || exit "$status"
    done
    for i in 0 1; do remote "$i" cleanup; done
  done
  trap - EXIT
  exit 0
fi

action=$2
shift 2
project=$(bash script/checkout_identity.sh slug)
state=.cross-host-isolation
owned() {
  docker ps -aq --filter "label=owner=$owner" --filter "label=com.docker.compose.project=$project"
}

stop_publisher() {
  if [[ -s "$state/publisher" ]]; then
    docker rm -f "$(<"$state/publisher")" >/dev/null
    rm -f "$state/publisher"
  fi
}

case "$action" in
  path) pwd -P ;;
  lan-ip)
    lan_ip=$(ip -4 route show default | awk 'NR == 1 {
      for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)
    }')
    : "${lan_ip:?The default IPv4 route must specify the LAN source address}"
    printf '%s\n' "$lan_ip"
    ;;
  preflight)
    [[ ! -e .env.local && ! -e setup.local.toml && ! -e "$state" &&
       ! -e example/worlds/cross_host_probe.sdf ]]
    [[ -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")" ]]
    docker image inspect "$image" >/dev/null
    ;;
  start)
    mode=$1 index=$2 partition=$3 lan_ip=$4 peer_ip=$5
    export GZ_PROBE_OWNER="$owner"
    if [[ "$mode" == default ]]; then
      mkdir "$state"
      bash script/checkout_identity.sh isolate >"$state/isolate.log"
      cp .env.local "$state/default.env"
      sed "s/<world name=\"pendulum\">/<world name=\"cross_host_$index\">/" \
        example/worlds/pendulum.sdf > example/worlds/cross_host_probe.sdf
      printf 'services:\n  headless:\n    labels:\n      ws: gazebo_ws\n      owner: "%s"\n' "$owner" > "$state/compose.yaml"
      cat > "$state/docker" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == run ]]; then
  if [[ ${4:-} == --user && ${6:-} == "${CONFIG_GEN_IMAGE:-}" && ${7:-} == tables ]]; then
    set -- "${@:1:4}" 1000:1000 "${@:6}"
  fi
  exec "$GZ_PROBE_DOCKER" run --label ws=gazebo_ws --label "owner=$GZ_PROBE_OWNER" "${@:2}"
fi
if [[ ${1:-} == compose && ${2:-} == -p && ${4:-} == -f ]]; then
  exec "$GZ_PROBE_DOCKER" "${@:1:5}" -f "$GZ_PROBE_OVERRIDE" "${@:6}"
fi
exec "$GZ_PROBE_DOCKER" "$@"
SH
      chmod +x "$state/docker"
      GZ_PROBE_DOCKER=$(command -v docker) GZ_PROBE_OVERRIDE="$PWD/$state/compose.yaml" \
        PATH="$PWD/$state:$PATH" ./script/setup.sh apply >"$state/setup.log" 2>&1 || {
          tail -5 "$state/setup.log" >&2
          exit 1
        }
      namespace=gzws
      sed -i -e "s/^DOCKER_HUB_USER=.*/DOCKER_HUB_USER=$namespace/" \
        -e '/^USER_GROUP=.*[[:space:]]/s/.*/USER_GROUP=user/' .env.generated
      image_tag="$namespace/$project:headless"
      if docker image inspect "$image_tag" >/dev/null 2>&1; then
        printf 'Probe image tag already exists: %s\n' "$image_tag" >&2
        exit 1
      fi
      docker tag "$image" "$image_tag"
      printf '%s\n' "$image_tag" > "$state/image-tag"
    fi
    sed -E '/^(GZ_CHECKOUT_ROS_DOMAIN_ID|ROS_DOMAIN_ID|GZ_PARTITION)=/d' "$state/default.env" > .env.local
    printf '\nROS_DOMAIN_ID=197\nGZ_PARTITION=%s\n' "$partition" >> .env.local
    expected_range=LOCALHOST
    expected_ip=127.0.0.1
    expected_relay=
    if [[ "$mode" == opt-in ]]; then
      sed -i -E '/^(ROS_AUTOMATIC_DISCOVERY_RANGE|GZ_IP)=/d' .env.local
      expected_range=SUBNET
      expected_ip=$lan_ip
      expected_relay=$peer_ip
      printf 'ROS_AUTOMATIC_DISCOVERY_RANGE=%s\nGZ_IP=%s\nGZ_RELAY=%s\nGZ_DISCOVERY_MSG_PORT=11317\nGZ_DISCOVERY_SRV_PORT=11318\n' \
        "$expected_range" "$expected_ip" "$expected_relay" >> .env.local
    fi
    printf '\nGZ_WORLD=/opt/gazebo/example/worlds/cross_host_probe.sdf\n' >> .env.local
    export GZ_PROBE_DOCKER
    GZ_PROBE_DOCKER=$(command -v docker)
    export GZ_PROBE_OVERRIDE="$PWD/$state/compose.yaml"
    export PATH="$PWD/$state:$PATH"
    all=$(docker ps -aq --filter "label=com.docker.compose.project=$project")
    [[ "$all" == "$(owned)" ]]
    stop_publisher
    if ! QUIET=1 ./script/run.sh -t headless -d >"$state/run.log" 2>&1; then
      tail -n 20 "$state/run.log" >&2
      exit 1
    fi
    container=$(owned)
    [[ -n "$container" && "$container" != *$'\n'* ]]
    environment=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$container")
    if grep -Eq '^(DISPLAY|WAYLAND_DISPLAY|XDG_RUNTIME_DIR|PULSE_SERVER)=' <<< "$environment"; then
      echo 'Unexpected desktop environment in headless container' >&2
      exit 1
    fi
    nohup ./script/exec.sh -t headless gz-up headless >"$state/gz-up.log" 2>&1 </dev/null &
    source script/ci/ros_io.sh
    network="container:$container"
    if [[ "$mode" == opt-in ]]; then network=host; fi
    docker run -d --init --network "$network" --ipc=none --label ws=gazebo_ws --label "owner=$owner" --env-file .env.local \
      -e GZ_IP=127.0.0.1 -e GZ_RELAY= -e "PROBE_IP=$expected_ip" -e "PROBE_RELAY=$expected_relay" \
      "$ROS_SIDECAR_IMAGE" bash -ec '
      exec ros2 topic pub -r 5 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: $1}}" --node-name "cross_host_pub_$1"
    ' bash "$((index + 1))" > "$state/publisher"
    printf '%s %s owner=%s ' "$(hostname -s)" "$mode" "$owner"
    docker exec "$container" bash -ec '
      printf "ROS_DOMAIN_ID=%s GZ_PARTITION=%s ROS_AUTOMATIC_DISCOVERY_RANGE=%s GZ_IP=%s GZ_RELAY=%s GZ_DISCOVERY_MSG_PORT=%s GZ_DISCOVERY_SRV_PORT=%s\n" \
        "$ROS_DOMAIN_ID" "$GZ_PARTITION" "$ROS_AUTOMATIC_DISCOVERY_RANGE" "${GZ_IP-<unset>}" \
        "${GZ_RELAY-<unset>}" "${GZ_DISCOVERY_MSG_PORT-<unset>}" "${GZ_DISCOVERY_SRV_PORT-<unset>}"
      [[ "$ROS_DOMAIN_ID" == 197 && "$GZ_PARTITION" == "$1" &&
         "$ROS_AUTOMATIC_DISCOVERY_RANGE" == "$2" && "${GZ_IP-}" == "$3" && "${GZ_RELAY-}" == "$4" ]]
      if [[ -n "$4" ]]; then
        [[ "${GZ_DISCOVERY_MSG_PORT-}" == 11317 && "${GZ_DISCOVERY_SRV_PORT-}" == 11318 ]]
      fi
    ' bash "$partition" "$expected_range" "$expected_ip" "$expected_relay"
    ;;
  listen)
    container=$(owned)
    sidecar=$(<"$state/publisher")
    docker exec "$container" timeout 45 bash -ec 'until gz topic -l | grep -Fxq /clock; do sleep 1; done'
    docker exec -d "$sidecar" bash /bridge/start.sh bash -ec '
      export GZ_IP="$PROBE_IP" GZ_RELAY="$PROBE_RELAY"
      exec ros2 run ros_gz_bridge parameter_bridge "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock" "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist"
    '
    docker exec -d "$sidecar" bash /bridge/start.sh bash -ec \
      'exec ros2 topic echo /clock rosgraph_msgs/msg/Clock --field clock.sec --qos-reliability best_effort >/tmp/ros-clock'
    docker exec -d "$container" bash -ec 'exec gz topic -e -t /clock >/tmp/gz-clock'
    docker exec -d "$container" bash -ec 'exec gz topic -e -t /cmd_vel >/tmp/gz-cmd'
    docker exec "$sidecar" timeout 30 bash -ec 'until grep -Eq "^[0-9]+$" /tmp/ros-clock; do sleep 1; done'
    docker exec "$container" timeout 30 bash -ec 'until [[ -s /tmp/gz-clock && -s /tmp/gz-cmd ]]; do sleep 1; done'
    ;;
  publish)
    source script/ci/ros_io.sh
    ports=()
    if [[ "$1" == opt-in ]]; then
      ports=(-e GZ_DISCOVERY_MSG_PORT=11317 -e GZ_DISCOVERY_SRV_PORT=11318)
    fi
    docker run --rm -i --network host --label ws=gazebo_ws --label "owner=$owner" \
      -e "GZ_PARTITION=$2" -e "GZ_IP=$3" -e "GZ_RELAY=$4" "${ports[@]}" \
      "$ROS_LAYER_IMAGE" python3 - <<'PYTHON'
import time
from gz.transport13 import Node
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.twist_pb2 import Twist

node = Node()
velocity = node.advertise('/cmd_vel', Twist)
clock = node.advertise('/clock', Clock)
cmd = Twist()
cmd.linear.x = 111
stamp = Clock()
stamp.sim.sec = 111111111
start = time.monotonic()
for i in range(150):
    if not velocity.publish(cmd) or not clock.publish(stamp):
        raise RuntimeError('publish failed')
    time.sleep(max(0, start + (i + 1) / 10 - time.monotonic()))
PYTHON
    ;;
  counts)
    container=$(owned)
    sidecar=$(<"$state/publisher")
    docker exec "$container" bash -ec 'grep -q "x: [12]$" /tmp/gz-cmd && grep -q "sim {" /tmp/gz-clock'
    docker exec "$sidecar" grep -Eq '^[0-9]{1,6}$' /tmp/ros-clock
    cmd=$(docker exec "$container" awk '$1=="x:" && $2==111 {n++} END {print n+0}' /tmp/gz-cmd)
    clock=$(docker exec "$container" awk '$1=="sec:" && $2==111111111 {n++} END {print n+0}' /tmp/gz-clock)
    ros=$(docker exec "$sidecar" awk '$1==111111111 {n++} END {print n+0}' /tmp/ros-clock)
    printf '%s %s gz_cmd=%s gz_clock=%s ros_clock=%s\n' "$(hostname -s)" "$1" "$cmd" "$clock" "$ros"
    if [[ "$1" == default ]]; then
      (( cmd == 0 && clock == 0 && ros == 0 ))
    else
      (( cmd > 0 && clock > 0 && ros > 0 ))
    fi
    ;;
  probe)
    mode=$1 index=$2
    docker exec -i "$(<"$state/publisher")" bash /bridge/start.sh timeout 115 python3 - \
      "$(hostname -s)" "$mode" "$index" <<'PY'
import os
import subprocess
import sys
import time

import rclpy
from geometry_msgs.msg import Twist

host, mode, index = sys.argv[1:]
local = int(index)
peer = 1 - local
topics = [f'/world/cross_host_{i}/stats' for i in range(2)]
ros_values = set()
ros_publishers = set()
peer_gz = False
rclpy.init()
node = rclpy.create_node(f'cross_host_probe_{local}')
subscriber = node.create_subscription(Twist, '/cmd_vel', lambda msg: ros_values.add(msg.linear.x), 10)
echoes = [None, None]
payload = [False, False]
ready = None
expected = mode == 'opt-in'
transport = dict(os.environ, GZ_IP=os.environ["PROBE_IP"])
if expected:
    transport.update(GZ_RELAY=os.environ["PROBE_RELAY"])
else:
    transport.pop("GZ_RELAY", None)
started = time.monotonic()
deadline = started + (100 if expected else 55)
try:
    while time.monotonic() < deadline:
        for i, topic in enumerate(topics):
            if payload[i]:
                continue
            proc = echoes[i]
            if proc is not None and proc.poll() is not None:
                payload[i] = proc.returncode == 0 and bool(proc.stdout.read().strip())
                proc.stdout.close()
                echoes[i] = None
            if not payload[i] and echoes[i] is None:
                echoes[i] = subprocess.Popen(
                    ['timeout', '10', 'gz', 'topic', '-e', '-t', topic, '-n', '1'],
                    stdout=subprocess.PIPE, env=transport,
                )
        rclpy.spin_once(node, timeout_sec=0.2)
        ros_publishers.update(endpoint.node_name for endpoint in node.get_publishers_info_by_topic('/cmd_vel'))
        if not peer_gz:
            topic_info = subprocess.check_output(['gz', 'topic', '-i', '-t', topics[peer]], text=True, timeout=5, env=transport)
            peer_gz = any(line.startswith('Publishers [') for line in topic_info.splitlines())
        peer_ros = peer + 1 in ros_values
        peer_ros_discovery = f'cross_host_pub_{peer + 1}' in ros_publishers
        observations = (peer_ros, peer_ros_discovery, peer_gz, payload[peer])
        now = time.monotonic()
        if ready is None and local + 1 in ros_values and payload[local]:
            ready = now
        if ready is not None and now - ready >= 20 and (not expected or all(observations)):
            break

    elapsed = 0 if ready is None else time.monotonic() - ready
    print(f'{host} {mode} observed_seconds={elapsed:.2f} local_ros={local + 1 in ros_values} '
          f'local_gz_payload={payload[local]} peer_ros_discovery={peer_ros_discovery} '
          f'peer_ros_payload={peer_ros} peer_gz_discovery={peer_gz} peer_gz_payload={payload[peer]}')
    if elapsed < 20 or any(observation != expected for observation in observations):
        sys.exit(1)
finally:
    for proc in echoes:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
    node.destroy_subscription(subscriber)
    node.destroy_node()
    rclpy.shutdown()
PY
    ;;
  cleanup)
    if [[ -d "$state" ]]; then
      stop_publisher
      containers=$(owned)
      if [[ -n "$containers" ]]; then
        while read -r container; do docker rm -f "$container" >/dev/null; done <<< "$containers"
      fi
      if [[ -f "$state/image-tag" ]]; then docker image rm "$(<"$state/image-tag")" >/dev/null; fi
      for directory in "${GZ_ROS_DOMAIN_RUNTIME_DIR:-/tmp}" "${GZ_ROS_DOMAIN_STATE_DIR:-/var/tmp}"; do
        for reservation in "$directory"/gazebo-ros-domain-*; do
          if [[ "$(readlink -- "$reservation")" == "$PWD" ]]; then rm -- "$reservation"; fi
        done
      done
      rm -f -- .env.local setup.local.toml example/worlds/cross_host_probe.sdf
      rm -rf -- "$state"
    fi
    printf '%s remaining owned project containers: %s\n' "$(hostname -s)" "$(owned | wc -l)"
    ;;
  *) exit 2 ;;
esac
