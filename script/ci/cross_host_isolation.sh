#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} != --remote ]]; then
  if (( $# != 2 )) || [[ $1 == "$2" || $1 == -* || $2 == -* ]]; then
    printf 'Usage: bash script/ci/cross_host_isolation.sh HOST_A HOST_B\n' >&2
    exit 2
  fi
  hosts=("$1" "$2")
  remote() {
    "${GZ_ISOLATION_SSH:-ssh}" -o BatchMode=yes "${hosts[$1]}" \
      'cd ~/work-60/gazebo && bash script/ci/cross_host_isolation.sh --remote' "${@:2}"
  }
  path_a=$(remote 0 path)
  path_b=$(remote 1 path)
  [[ "$path_a" == "$path_b" ]] || { printf 'Checkout paths differ\n' >&2; exit 1; }
  printf 'Both hosts resolved the same physical checkout path (~/work-60/gazebo)\n'
  for i in 0 1; do remote "$i" preflight; done
  cleanup() {
    local status=$? i
    for i in 0 1; do remote "$i" cleanup || status=1; done
    exit "$status"
  }
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  status=0
  for mode in default opt-in; do
    for i in 0 1; do
      printf '%s %s: isolate, run headless, exec gz-up headless, publish /cmd_vel\n' "${hosts[i]}" "$mode"
      remote "$i" start "$mode" "$i"
    done
    remote 0 probe "$mode" 0 &
    first=$!
    remote 1 probe "$mode" 1 &
    second=$!
    wait "$first" || status=1
    wait "$second" || status=1
  done
  exit "$status"
fi

action=$2
shift 2
owner=gazebo-60
project=$(bash script/checkout_identity.sh slug)
image=gazebo:issue-60-headless
state=.cross-host-isolation
owned() {
  docker ps -aq --filter "label=owner=$owner" --filter "label=com.docker.compose.project=$project"
}

case "$action" in
  path) pwd -P ;;
  preflight)
    [[ ! -e .env.local && ! -e setup.local.toml && ! -e "$state" &&
       ! -e example/worlds/cross_host_probe.sdf ]]
    [[ -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")" ]]
    docker image inspect "$image" >/dev/null
    ;;
  start)
    mode=$1 index=$2
    if [[ "$mode" == default ]]; then
      mkdir "$state"
      bash script/checkout_identity.sh isolate >"$state/isolate.log"
      cp .env.local "$state/default.env"
      sed "s/<world name=\"pendulum\">/<world name=\"cross_host_$index\">/" \
        example/worlds/pendulum.sdf > example/worlds/cross_host_probe.sdf
      printf 'services:\n  headless:\n    labels:\n      owner: %s\n' "$owner" > "$state/compose.yaml"
      cat > "$state/docker" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == compose && ${2:-} == -p && ${4:-} == -f ]]; then
  exec "$GZ_PROBE_DOCKER" "${@:1:5}" -f "$GZ_PROBE_OVERRIDE" "${@:6}"
fi
exec "$GZ_PROBE_DOCKER" "$@"
SH
      chmod +x "$state/docker"
      ./script/setup.sh apply >"$state/setup.log" 2>&1
      image_tag=$(sed -n 's/^DOCKER_HUB_USER=//p' .env.generated)/"$project":headless
      if docker image inspect "$image_tag" >/dev/null 2>&1; then
        printf 'Probe image tag already exists: %s\n' "$image_tag" >&2
        exit 1
      fi
      docker tag "$image" "$image_tag"
      printf '%s\n' "$image_tag" > "$state/image-tag"
    else
      sed -E '/^(GZ_CHECKOUT_ROS_DOMAIN_ID|ROS_DOMAIN_ID|GZ_PARTITION|ROS_AUTOMATIC_DISCOVERY_RANGE)=/d' \
        "$state/default.env" > .env.local
      lan_ip=$(ip -4 route show default | awk 'NR == 1 {
        for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)
      }')
      : "${lan_ip:?The default IPv4 route must specify the LAN source address}"
      printf '\nROS_DOMAIN_ID=197\nGZ_PARTITION=gazebo-cross-host-control\nROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET\nGZ_IP=%s\n' \
        "$lan_ip" >> .env.local
    fi
    printf '\nGZ_WORLD=/opt/gazebo/example/worlds/cross_host_probe.sdf\n' >> .env.local
    export GZ_PROBE_DOCKER
    GZ_PROBE_DOCKER=$(command -v docker)
    export GZ_PROBE_OVERRIDE="$PWD/$state/compose.yaml"
    export PATH="$PWD/$state:$PATH"
    all=$(docker ps -aq --filter "label=com.docker.compose.project=$project")
    [[ "$all" == "$(owned)" ]]
    if ! QUIET=1 ./script/run.sh -t headless -d >"$state/run.log" 2>&1; then
      tail -n 20 "$state/run.log" >&2
      exit 1
    fi
    container=$(owned)
    [[ -n "$container" && "$container" != *$'\n'* ]]
    nohup ./script/exec.sh -t headless gz-up headless >"$state/gz-up.log" 2>&1 </dev/null &
    docker exec -d "$container" bash -ec '
      source /opt/ros/jazzy/setup.bash
      exec ros2 topic pub -r 5 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: $1}}" --node-name "cross_host_pub_$1"
    ' bash "$((index + 1))"
    printf '%s %s owner=%s ' "$(hostname -s)" "$mode" "$owner"
    docker exec "$container" bash -c '
      printf "ROS_DOMAIN_ID=%s GZ_PARTITION=%s ROS_AUTOMATIC_DISCOVERY_RANGE=%s GZ_IP=%s\n" \
        "$ROS_DOMAIN_ID" "$GZ_PARTITION" "$ROS_AUTOMATIC_DISCOVERY_RANGE" "${GZ_IP-<unset>}"
    '
    ;;
  probe)
    mode=$1 index=$2
    docker exec -i "$(owned)" bash -ec 'source /opt/ros/jazzy/setup.bash; exec timeout 65 python3 - "$@"' \
      bash "$(hostname -s)" "$mode" "$index" <<'PY'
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
echoes = [
    subprocess.Popen(['gz', 'topic', '-e', '-t', topic, '-n', '1'], stdout=subprocess.PIPE)
    for topic in topics
]
ready = None
deadline = time.monotonic() + 55
try:
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.2)
        ros_publishers.update(endpoint.node_name for endpoint in node.get_publishers_info_by_topic('/cmd_vel'))
        topic_info = subprocess.check_output(['gz', 'topic', '-i', '-t', topics[peer]], text=True, timeout=5)
        peer_gz |= any(line.startswith('Publishers [') for line in topic_info.splitlines())
        if ready is None and local + 1 in ros_values and echoes[local].poll() == 0:
            ready = time.monotonic()
        if ready is not None and time.monotonic() - ready >= 20:
            break

    elapsed = 0 if ready is None else time.monotonic() - ready
    payload = [proc.poll() == 0 and bool(proc.stdout.read().strip()) for proc in echoes]
    peer_ros = peer + 1 in ros_values
    peer_ros_discovery = f'cross_host_pub_{peer + 1}' in ros_publishers
    print(f'{host} {mode} observed_seconds={elapsed:.2f} local_ros={local + 1 in ros_values} '
          f'local_gz_payload={payload[local]} peer_ros_discovery={peer_ros_discovery} '
          f'peer_ros_payload={peer_ros} peer_gz_discovery={peer_gz} peer_gz_payload={payload[peer]}')
    expected = mode == 'opt-in'
    if elapsed < 20 or not payload[local] or any(
        observation != expected for observation in (peer_ros, peer_ros_discovery, peer_gz, payload[peer])
    ):
        sys.exit(1)
finally:
    for proc in echoes:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=5)
    node.destroy_subscription(subscriber)
    node.destroy_node()
    rclpy.shutdown()
PY
    ;;
  cleanup)
    if [[ -d "$state" ]]; then
      containers=$(owned)
      if [[ -n "$containers" ]]; then
        while read -r container; do docker rm -f "$container" >/dev/null; done <<< "$containers"
      fi
      if [[ -f "$state/image-tag" ]]; then docker image rm "$(<"$state/image-tag")" >/dev/null; fi
      for reservation in /tmp/gazebo-ros-domain-*; do
        if [[ "$(readlink -- "$reservation")" == "$PWD" ]]; then rm -- "$reservation"; fi
      done
      rm -f -- .env.local setup.local.toml example/worlds/cross_host_probe.sdf
      rm -rf -- "$state"
    fi
    printf '%s remaining owned project containers: %s\n' "$(hostname -s)" "$(owned | wc -l)"
    ;;
  *) exit 2 ;;
esac
