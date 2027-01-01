setup() {
  repo=${GZ_TEST_ROOT:-$(cd "$BATS_TEST_DIRNAME/../../../.." && pwd)}
  export FILE_PATH="$BATS_TEST_TMPDIR/checkout"
  mkdir -p "$FILE_PATH/config"
  ln -s "$repo/script" "$FILE_PATH/script"
  ln -s "$repo/.base" "$FILE_PATH/.base"
  printf '%s\n' 'USER_NAME=tester' 'IMAGE_NAME=gazebo' 'DOCKER_HUB_USER=local' \
    'PROJECT_NAME=local-gazebo-demo' "WS_PATH=$FILE_PATH" > "$FILE_PATH/.env.generated"
  export POST_RUN_DRYRUN=1
  viewer_ref=$(python3 -c 'import json, sys
images = json.load(open(sys.argv[1]))["images"]
print(next(f"{tag}@{digest}" for tag, digest in images.items() if "/gazebo_web_viewer:" in tag))' "$repo/config/upstream-versions.json")
}

teardown() {
  local reservation
  for reservation in /tmp/gazebo-ros-domain-*; do
    if [[ "$(readlink -- "$reservation")" == "$BATS_TEST_TMPDIR/"* ]]; then rm -- "$reservation"; fi
  done
}

@test "detached stream runs the pinned viewer and stop removes the same name" {
  run bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  grep -Fx "docker pull $viewer_ref" <<< "$output"
  [[ "$output" == *'--name tester-gazebo-viewer-demo'* ]]
  [[ "$output" == *'--network=container:local-gazebo-demo-stream-1'* ]]
  [[ "$output" == *'GZ_WS_HOST=127.0.0.1'* && "$output" == *'GZ_WS_PORT=9002'* ]]
  [[ "$output" == *'SERVE_PORT=5173'* ]]
  run bash "$repo/script/hooks/post/stop.sh"
  [ "$status" -eq 0 ]
  [ "$output" = 'docker rm -f tester-gazebo-viewer-demo' ]
}

@test "viewer hook gates on detached stream, explicit workload and opt-out" {
  for args in '-t headless -d' '-t stream' '-t stream -d -- bash'; do
    read -r -a argv <<< "$args"
    run bash "$repo/script/hooks/post/run.sh" "${argv[@]}"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
  done
  run env GZ_SKIP_STREAM_POST_RUN=1 bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "host yaml handles absent files, quoted IP and invalid port" {
  source "$repo/script/host_yaml.sh"
  file="$FILE_PATH/config/host.yaml"
  run resolve_port "$file" ws
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  printf 'network:\n  public_ip: "192.0.2.10" # comment\nstream:\n  ports:\n    ws: 65536\n' > "$file"
  run resolve_public_ip "$file"
  [ "$status" -eq 0 ]
  [ "$output" = 192.0.2.10 ]
  run resolve_port "$file" ws
  [ "$status" -ne 0 ]
}

@test "host values reach the viewer and gz-up with workload env precedence" {
  file="$FILE_PATH/config/host.yaml"
  cat > "$file" <<'YAML'
network:
  public_ip: '192.0.2.10'
physics_engine: dart
stream:
  ports:
    ws: 19002
    serve: 15173
  auth_key: test-key
  publication_hz: 20
YAML
  run env GZ_VIEWER_IMAGE=local-viewer GZ_WS_PORT=19003 bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  [[ "$output" == *'docker pull local-viewer'* && "$output" == *'GZ_WS_HOST=192.0.2.10'* ]]
  [[ "$output" == *'GZ_WS_PORT=19003'* && "$output" == *'SERVE_PORT=15173'* ]]
  [[ "$output" == *'GZ_WS_AUTH_KEY=test-key'* && "$output" == *'/etc/host.yaml:ro'* ]]
  [[ "$output" == *':/etc/gazebo/stream.env'* ]]
  export GZ_HOST_CONFIG="$file" GZ_UP_LAUNCH_TMPL="$repo/config/gazebo/websocket.gzlaunch.tmpl"
  run bash "$repo/script/gz-up.sh" render-launch
  [ "$status" -eq 0 ]
  [[ "$output" == *'<port>19002</port>'* && "$output" == *'test-key'* && "$output" == *'>20<'* ]]
  run env GZ_WS_PORT=19003 bash "$repo/script/gz-up.sh" render-launch
  [ "$status" -eq 0 ]
  [[ "$output" == *'<port>19003</port>'* ]]
}

@test "same-basename checkouts get distinct identities and shared identity is guarded" {
  mkdir -p "$BATS_TEST_TMPDIR"/{a,b}/gazebo
  one="$BATS_TEST_TMPDIR/a/gazebo"
  two="$BATS_TEST_TMPDIR/b/gazebo"
  for checkout in "$one" "$two"; do
    bash "$repo/script/checkout_identity.sh" isolate "$checkout"
    slug=$(bash "$repo/script/checkout_identity.sh" slug "$checkout")
    grep -Fx "rule = \"string:$slug\"" "$checkout/setup.local.toml"
    grep -Fx "name = \"$slug\"" "$checkout/setup.local.toml"
  done
  ! cmp -s "$one/setup.local.toml" "$two/setup.local.toml"
  sed -i 's/PROJECT_NAME=.*/PROJECT_NAME=local-gazebo/' "$FILE_PATH/.env.generated"
  for verb in build run stop; do
    run bash "$repo/script/hooks/pre/$verb.sh"
    [ "$status" -eq 3 ]
    [[ "$output" == *'checkout_identity.sh isolate'* ]]
  done
  run env GZ_ALLOW_SHARED_IDENTITY=1 bash "$repo/script/hooks/pre/stop.sh"
  [ "$status" -eq 0 ]
}

@test "cache directories belong to the host user and a missing bind gets a repair command" {
  bash "$repo/script/init_gazebo_dirs.sh"
  for name in gz-sim/{fuel,gui,log} ros/log; do
    [ "$(stat -c '%u' "$FILE_PATH/$name")" -eq "$(id -u)" ]
  done
  cp "$repo/setup.gazebo_sample.toml" "$FILE_PATH/setup.toml"
  mkdir -p "$FILE_PATH"/{example,models}
  run bash "$repo/script/hooks/pre/run.sh" -t headless -d
  [ "$status" -ne 0 ]
  [[ "$output" == *"mkdir -p $FILE_PATH/sim_asset"* ]]
  mkdir "$FILE_PATH/sim_asset"
  run bash "$repo/script/hooks/pre/run.sh" -t headless -d
  [ "$status" -eq 0 ]
  grep -Eq '^ROS_DOMAIN_ID=([1-9][0-9]?|10[01])$' "$FILE_PATH/.env.local"
  grep -Fx 'ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST' "$FILE_PATH/.env.local"
  grep -Eq '^GZ_PARTITION=gazebo-[a-f0-9]+$' "$FILE_PATH/.env.local"
}

@test "dart selects the installed dartsim plugin and resolves a mounted model" {
  mkdir -p "$FILE_PATH/bin" "$FILE_PATH/sim_asset"
  touch "$FILE_PATH/sim_asset/custom.sdf"
  cat > "$FILE_PATH/bin/sed" <<'SH'
#!/bin/bash
# Let the stub server finish just after the first diagnostic snapshot.
if [[ "$1" == -E && "$2" == *x1b* && ! -e "$GZ_TEST_SNAPSHOT" ]]; then
  /usr/bin/sed "$@"
  touch "$GZ_TEST_SNAPSHOT"
  sleep 0.5
else
  exec /usr/bin/sed "$@"
fi
SH
  cat > "$FILE_PATH/bin/gz" <<'SH'
#!/bin/bash
for ((attempt = 0; attempt < 50; attempt++)); do
  if [[ -e "$GZ_TEST_SNAPSHOT" ]]; then break; fi
  sleep 0.02
done
printf '%s\n' "$@"
echo '[Dbg] [Physics.cc:906] Loaded [gz::physics::dartsim::Plugin] from library [/lib/libgz-physics-dartsim-plugin.so]'
echo '[Msg] Serving world names on [/gazebo/worlds]'
SH
  chmod +x "$FILE_PATH/bin/gz" "$FILE_PATH/bin/sed"
  printf 'physics_engine: dart\n' > "$FILE_PATH/config/host.yaml"
  run env ROS_DISTRO= PATH="$FILE_PATH/bin:$PATH" GZ_WORLD=custom.sdf \
    ROS_DOMAIN_ID=42 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST GZ_PARTITION=test-dart \
    GZ_TEST_SNAPSHOT="$FILE_PATH/first-snapshot" \
    MODEL_PATH="$FILE_PATH/sim_asset" GZ_HOST_CONFIG="$FILE_PATH/config/host.yaml" \
    bash "$repo/script/gz-up.sh" headless
  [ "$status" -eq 0 ]
  [[ "$output" == *$'--physics-engine\ngz-physics-dartsim-plugin\n'* ]]
  [[ "$output" == *"$FILE_PATH/sim_asset/custom.sdf"* ]]
}

@test "viewer startup calls Docker with effective settings and stops only its project viewer" {
  export POST_RUN_DRYRUN=0
  export DOCKER_CALLS="$BATS_TEST_TMPDIR/docker-calls"
  mkdir "$FILE_PATH/bin"
  export PATH="$FILE_PATH/bin:$PATH"
  cat > "$FILE_PATH/bin/docker" <<'DOCKER'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$DOCKER_CALLS"
case "$1 $2" in
  'ps -q') echo stream-id ;;
  'ps -aq') echo viewer-id ;;
  'inspect --format') printf 'GZ_WS_PORT=19003\nGZ_WS_AUTH_KEY=live-test\nSERVE_PORT=15173\n' ;;
  'image inspect') exit 1 ;;
  'exec stream-id') echo tester ;;
esac
DOCKER
  chmod +x "$FILE_PATH/bin/docker"
  printf 'network:\n  public_ip: "192.0.2.10"\n' > "$FILE_PATH/config/host.yaml"
  run env GZ_SKIP_STREAM_POST_RUN=1 bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  [ ! -e "$DOCKER_CALLS" ]

  run bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  grep -Fx "pull $viewer_ref" "$DOCKER_CALLS"
  grep -Fx "cp $FILE_PATH/config/host.yaml stream-id:/etc/host.yaml" "$DOCKER_CALLS"
  grep -F -- "run --rm -d --network=container:stream-id --name tester-gazebo-viewer-demo" "$DOCKER_CALLS"
  grep -F -- "-v $FILE_PATH/config/host.yaml:/etc/host.yaml:ro -e GZ_WS_HOST=192.0.2.10 -e GZ_WS_PORT=19003 -e GZ_WS_AUTH_KEY=live-test -e SERVE_PORT=15173" "$DOCKER_CALLS"

  : > "$DOCKER_CALLS"
  run bash "$repo/script/hooks/post/stop.sh"
  [ "$status" -eq 0 ]
  grep -Fx 'ps -aq --filter name=^/tester-gazebo-viewer-demo$ --filter label=org.gazebo.viewer.project=local-gazebo-demo' "$DOCKER_CALLS"
  grep -Fx 'rm -f tester-gazebo-viewer-demo' "$DOCKER_CALLS"
}

@test "viewer starts for the equals form of the stream target" {
  run env LANG=en_US.UTF-8 bash "$repo/script/run.sh" --detach --target=stream --help
  [ "$status" -eq 0 ]
  [[ "$output" == *'--detach'* ]]

  run bash "$repo/script/hooks/post/run.sh" --target=stream --detach
  [ "$status" -eq 0 ]
  [[ "$output" == *'docker run --rm -d'* ]]
}

@test "viewer pull failure removes the stream container and names both images" {
  export DOCKER_CALLS="$BATS_TEST_TMPDIR/docker-calls"
  mkdir "$FILE_PATH/bin"
  cat > "$FILE_PATH/bin/docker" <<'DOCKER'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$DOCKER_CALLS"
case "$1 $2" in
  'ps -q') echo stream-id ;;
  'inspect --format') echo GZ_WS_PORT=9002 ;;
  'image inspect') exit 1 ;;
  'pull local-viewer') echo 'registry unavailable' >&2; exit 1 ;;
  'rm -f') [[ "$3" == stream-id ]] ;;
  *) echo "unexpected docker call: $*" >&2; exit 2 ;;
esac
DOCKER
  chmod +x "$FILE_PATH/bin/docker"
  run env POST_RUN_DRYRUN=0 PATH="$FILE_PATH/bin:$PATH" GZ_VIEWER_IMAGE=local-viewer \
    bash "$repo/script/hooks/post/run.sh" -t stream -d
  [ "$status" -ne 0 ]
  [[ "$output" == *'registry unavailable'* ]]
  [[ "$output" == *GZ_VIEWER_IMAGE* && "$output" == *"$viewer_ref"* ]]
  grep -Fx 'rm -f stream-id' "$DOCKER_CALLS"
  [[ "$output" != *'unexpected docker call'* ]]
}

@test "pre-run warns when an operator volume list drops repository mounts" {
  mkdir -p "$FILE_PATH"/{assets,logs}
  cat > "$FILE_PATH/setup.toml" <<'TOML'
[[volumes]]
source = "./assets"
target = "/sim_asset"

[[volumes]]
source = "./logs"
target = "/sim_logs"
TOML
  printf '%s\n' '[env]' > "$FILE_PATH/setup.local.toml"
  run bash "$repo/script/hooks/pre/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  [[ "$output" != *WARNING* ]]

  cat > "$FILE_PATH/setup.local.toml" <<'TOML'
[[volumes]]
source = "./assets"
target = "/sim_asset"
mode = "ro"
TOML
  run bash "$repo/script/hooks/pre/run.sh" -t stream -d
  [ "$status" -eq 0 ]
  [[ "$output" == *'WARNING: setup.local.toml is missing these mounts from setup.toml:'* ]]
  [[ "$output" == *'./logs:/sim_logs'* && "$output" != *'./assets:/sim_asset'* ]]
}

@test "installed run wrapper accepts the equals form in the flat tooling layout" {
  run bash /lint/run.sh --detach --target=stream --help
  [ "$status" -eq 0 ]
  [[ "$output" == *'--detach'* ]]
}

@test "visual CI fails before recording when the pinned viewer tag is missing" {
  local ci="$BATS_TEST_TMPDIR/visual-repo/script/ci"
  local missing="$viewer_ref"
  mkdir -p "$ci" "$FILE_PATH/bin"
  cp "$repo/script/ci/stream_visual_e2e.sh" "$ci/stream_visual_e2e.sh"
  cat > "$FILE_PATH/bin/docker" <<'DOCKER'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$CI_CALLS"
echo 'manifest unknown' >&2
exit 1
DOCKER
  cat > "$FILE_PATH/bin/git" <<'GIT'
#!/usr/bin/env bash
printf 'git %s\n' "$*" >> "$CI_CALLS"
GIT
  printf 'echo recorder >> "$CI_CALLS"\n' > "$ci/record_pendulum.sh"
  chmod +x "$FILE_PATH/bin/"{docker,git}
  local calls="$BATS_TEST_TMPDIR/ci-calls"

  run env -u GZ_VIEWER_IMAGE -u VIEWER_IMAGE -u VIEWER_SRC \
    CI_CALLS="$calls" PATH="$FILE_PATH/bin:$PATH" bash "$ci/stream_visual_e2e.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *'manifest unknown'* ]]
  [[ "$output" == *"Could not pull pinned viewer image $missing"* ]]
  [ "$(cat "$calls")" = "pull $missing" ]
}
