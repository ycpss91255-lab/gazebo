set -euo pipefail
docker run --rm --init --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
  -e GZ_IP=127.0.0.1 -e "GZ_PARTITION=gazebo-io-$$" \
  -e ROS_DOMAIN_ID=78 -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
  -e GZ_IO_PLUGIN=io_layer:attach -e GZ_IO_PLUGIN_PATH=/layer -e GZ_IO_DIR=/tmp/io \
  -v "$PWD:/repo:ro" -v "$PWD/test/integration/io_layer.py:/layer/io_layer.py:ro" \
  -w /repo --entrypoint bash "${GZ_HEADLESS_IMAGE:?}" -ec '
    mkdir "$GZ_IO_DIR"
    echo stale > "$GZ_IO_DIR/ready"
    timeout 90 bash script/run_scene.sh example/worlds/pendulum.sdf --driver /repo/test/integration/io_layer.py
    test -z "$(ls -A "$GZ_IO_DIR")"
  '
