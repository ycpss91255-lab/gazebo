#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
image="${GZ_HEADLESS_IMAGE:?Set GZ_HEADLESS_IMAGE to the built headless image}"
source script/ci/isolation_pair.sh
worlds=()
for instance in 0 1; do
  root="$scratch/$instance"
  worlds+=("isolation_$instance")
  sed "s/<world name=\"pendulum\">/<world name=\"${worlds[instance]}\">/" \
    example/worlds/pendulum.sdf > "$root/world.sdf"
  container=$(docker run -d --init --network host --ipc host --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
    --name "gazebo-$suffix-$instance" --env-file "$root/.env.local" \
    --mount "type=bind,src=$root,dst=/worlds,readonly" \
    -e GZ_WORLD=/worlds/world.sdf "$image" gz-up headless)
  containers+=("$container")
done

probe() {
  local observer=$1 identity=$2
  docker exec -i -e "GZ_PARTITION=${partitions[identity]}" "${containers[observer]}" \
    timeout 40 python3 - "/world/${worlds[identity]}/stats" "/world/${worlds[1-identity]}/stats" <<'PY'
import subprocess
import sys
import time

expected, foreign = sys.argv[1:]
deadline = time.monotonic() + 25
ready_since = None
while time.monotonic() < deadline:
    topics = subprocess.check_output(['gz', 'topic', '-l'], text=True, timeout=5).splitlines()
    if foreign in topics:
        sys.exit(f'Foreign Gazebo topic visible: {foreign}')
    if expected in topics:
        ready_since = ready_since or time.monotonic()
        if time.monotonic() - ready_since >= 3:
            break
    else:
        ready_since = None
    time.sleep(0.1)
else:
    sys.exit(f'Expected Gazebo topic missing: {expected}')
echo = subprocess.check_output(['gz', 'topic', '-e', '-t', expected, '-n', '1'],
                               text=True, timeout=8)
if not echo.strip():
    sys.exit(f'No Gazebo message received on {expected}')
print(f'Only {expected} visible among probe worlds, received stats')
PY
}

for instance in 0 1; do
  probe "$instance" "$instance"
  probe "$instance" "$((1 - instance))"
done
