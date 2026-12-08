setup() {
  SCRIPT="${GZ_TEST_ROOT:-${BATS_TEST_DIRNAME}/../../../..}/script/ci/uid_matrix.sh"
  export DOCKER_LOG="${BATS_TEST_TMPDIR}/docker.log"
  unset BASE_IMAGE UID_MATRIX_OWNER
  cat > "${BATS_TEST_TMPDIR}/docker" <<'STUB'
printf '%s\n' "$*" >> "$DOCKER_LOG"
exit 99
STUB
  chmod +x "${BATS_TEST_TMPDIR}/docker"
  export PATH="${BATS_TEST_TMPDIR}:${PATH}"
}

@test "uid_matrix help prints usage without Docker" {
  run bash "$SCRIPT" --help
  [ "$status" -eq 0 ]
  [[ "$output" == *Usage*--dry-run*--no-gpu* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "uid_matrix rejects an unknown option before calling Docker" {
  run bash "$SCRIPT" --unknown-option
  [ "$status" -eq 2 ]
  [[ "$output" == *'Unknown option: --unknown-option'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "uid_matrix dry run plans each CPU build and bind-mounted probe" {
  export BASE_IMAGE=ubuntu:22.04
  run bash "$SCRIPT" --no-gpu --dry-run
  [ "$status" -eq 0 ]
  [ ! -e "$DOCKER_LOG" ]
  [[ "$output" == *"docker pull $BASE_IMAGE"* ]]

  local id build tag probe
  for id in 1000 1001 2345; do
    build=$(printf '%s\n' "$output" | awk -v id="$id" '
      /^docker build / && $0 ~ "USER_UID=" id " --build-arg USER_GID=" id " " {print}
    ')
    [[ "$build" == "docker build --target devel --tag gazebo-uid-matrix:$id-$id-"* ]]
    [[ "$build" == *"BASE_IMAGE=$BASE_IMAGE "*'USER_NAME=uidcheck --build-arg USER_GROUP=uidcheck '* ]]
    tag=$(awk '{print $6}' <<< "$build")
    probe=$(printf '%s\n' "$output" | awk -v tag="$tag" '
      /^docker run / && index($0, " " tag " bash ") {print}
    ')
    [[ "$probe" == "docker run --rm --name "*' --label owner=gazebo-uid-matrix '* ]]
    [[ "$probe" == *' --env NVIDIA_VISIBLE_DEVICES=void --mount '*'/mnt/uid-matrix '* ]]
    [[ "$probe" == *whoami*HOME*'touch .uid-matrix'*'/mnt/uid-matrix/created'*" uid-matrix $id $id " ]]
  done
  [[ "$output" != *--gpus* && "$output" != *--runtime=nvidia* ]]
}

@test "uid_matrix warns when an overridden base lacks UID 1000" {
  export BASE_IMAGE=ubuntu:22.04
  cat > "${BATS_TEST_TMPDIR}/getent" <<'STUB'
exit 2
STUB
  cat > "${BATS_TEST_TMPDIR}/docker" <<'STUB'
printf '%s\n' "$1" >> "$DOCKER_LOG"
case "$1" in
  pull) exit 0 ;;
  run) shift 7; exec bash "$@" ;;
  build) exit 99 ;;
esac
STUB
  chmod +x "${BATS_TEST_TMPDIR}/getent"
  run bash "$SCRIPT" --no-gpu
  [ "$status" -eq 99 ]
  [[ "$output" == *"Warning: $BASE_IMAGE has no account at UID 1000"* ]]
  [[ "$output" == *"1000:1000 case will exercise account creation without a UID collision"* ]]
  [[ $(<"$DOCKER_LOG") == $'pull\nrun\nbuild\ncontainer\nimage' ]]
}
