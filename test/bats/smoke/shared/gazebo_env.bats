#!/usr/bin/env bats
#
# Repo-specific runtime smoke tests. Exercise the `devel` image built
# from this repo's Dockerfile, via the `devel-test` stage. Use the shared
# helpers in test_helper.bash (assert_cmd_installed, assert_file_exists,
# assert_dir_exists, assert_file_owned_by, assert_pip_pkg, ...) to keep
# assertions terse. Add one assertion per meaningful installation
# artifact. Assertions here run on EVERY -test stage (shared/), so keep
# them to the universal surface; put stage-specific checks under
# test/bats/smoke/<stage>/.

setup() {
  load "${BATS_TEST_DIRNAME}/test_helper"
}

@test "entrypoint.sh is installed and executable" {
  assert_file_exists /entrypoint.sh
  assert [ -x /entrypoint.sh ]
}

@test "bash is available on PATH" {
  assert_cmd_installed bash
}
# ---- [gazebo] -----------------------------------------------------------

_ros() { bash -c "source /opt/ros/\${ROS_DISTRO}/setup.bash && $1"; }

@test "gz sim is Gazebo Harmonic (gz-sim 8)" {
  run _ros "gz sim --versions"
  assert_success
  assert_output --regexp '^8\.'
}

@test "gz-launch WebsocketServer plugin is installed" {
  run _ros "gz launch --versions"
  assert_success
  assert_output --regexp '^7\.'
  run bash -c 'ls /opt/ros/${ROS_DISTRO}/opt/gz_launch_vendor/lib/gz-launch-*/plugins/libgz-launch-websocket-server.so'
  assert_success
}

@test "ros_gz_bridge is installed" {
  assert [ -d "/opt/ros/${ROS_DISTRO}/share/ros_gz_bridge" ]
}

@test "gz-up is on PATH and executable" {
  assert_cmd_installed gz-up
}

@test "gz-up render-launch renders defaults" {
  run gz-up render-launch
  assert_success
  assert_output --partial "<port>9002</port>"
  assert_output --partial "<publication_hz>120</publication_hz>"
  assert_output --partial "<max_connections>-1</max_connections>"
  refute_output --partial "@@"
  refute_output --partial "authorization_key"
}

@test "gz-up render-launch injects port and auth key" {
  run env GZ_WS_PORT=9100 GZ_WS_AUTH_KEY=s3cret gz-up render-launch
  assert_success
  assert_output --partial "<port>9100</port>"
  assert_output --partial "<authorization_key>s3cret</authorization_key>"
}

@test "gz-up render-launch honors an explicit publication rate" {
  run env GZ_WS_PUBLICATION_HZ=60 gz-up render-launch
  assert_success
  assert_output --partial "<publication_hz>60</publication_hz>"
}

@test "gz-up rejects a port with a leading zero" {
  run env GZ_WS_PORT=09002 gz-up render-launch
  assert_failure
}

@test "gz-up rejects an out-of-range port" {
  run env GZ_WS_PORT=70000 gz-up render-launch
  assert_failure
}

@test "gz-up rejects an auth key that would need XML escaping" {
  run env GZ_WS_AUTH_KEY='a</authorization_key><x>' gz-up render-launch
  assert_failure
}

@test "gz-up rejects an unknown mode" {
  run gz-up bogus
  assert_failure
}

@test "Gazebo and ROS cache mount parents are writable for the runtime user" {
  [ -w "$HOME/.gz" ]
  [ -w "$HOME/.gz/sim" ]
  [ -w "$HOME/.ros" ]
}
