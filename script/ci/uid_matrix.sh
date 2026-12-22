#!/usr/bin/env bash
set -euo pipefail

dry_run=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --no-gpu) ;;
    --help|-h)
      echo 'Usage: uid_matrix.sh [--dry-run] [--no-gpu]'
      echo 'Runs CPU-only checks. BASE_IMAGE and APT_MIRROR_UBUNTU override build inputs.'
      exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

docker_cmd() {
  if "$dry_run"; then
    printf '%q ' docker "$@"
    printf '\n'
  else
    docker "$@"
  fi
}

scratch=$(mktemp -d)
run_id=${scratch##*.}
label=${UID_MATRIX_OWNER:-gazebo-uid-matrix}
tag=
name=

cleanup() {
  if [[ -n "$name" ]]; then
    docker_cmd container rm -f "$name" >/dev/null 2>&1 || true
  fi
  if [[ -n "$tag" ]]; then
    docker_cmd image rm "$tag" >/dev/null 2>&1 || true
  fi
  rm -rf -- "$scratch"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

probe=$(cat <<'PROBE'
  name=$(whoami)
  uid=$(id -u)
  gid=$(id -g)
  printf 'whoami=%s uid=%s gid=%s HOME=%s workspace=%s\n' "$name" "$uid" "$gid" "$HOME" "$PWD"
  [[ "$name" == uidcheck && "$uid" == "$1" && "$gid" == "$2" ]]
  [[ "$HOME" == "/home/$name" && -w "$HOME" && "$PWD" == "$HOME/work" ]]
  sudo -n true
  touch .uid-matrix
  [[ "$(stat -c '%u:%g' .uid-matrix)" == "$1:$2" ]]
  printf 'workspace writable\n'
  printf '%s\n' "$1:$2" > /mnt/uid-matrix/created
PROBE
)

base_image=${BASE_IMAGE:-ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09}
docker_cmd pull "$base_image"
docker_cmd run --rm --label "owner=$label" --entrypoint /bin/bash "$base_image" -euc '
  if account=$(getent passwd 1000); then
    printf "Base UID 1000: %s\n" "${account%%:*}"
  elif [[ "$1" == ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 ]]; then
    echo "Expected the default base to ship an account at UID 1000" >&2
    exit 1
  else
    printf "Warning: %s has no account at UID 1000. The 1000:1000 case will exercise account creation without a UID collision.\n" "$1" >&2
  fi
' uid-matrix "$base_image"

for pair in 1000:1000 1001:1001 2345:2345; do
  uid=${pair%:*}
  gid=${pair#*:}
  tag="gazebo-uid-matrix:${uid}-${gid}-${run_id,,}"
  name="gazebo-uid-matrix-${uid}-${gid}-${run_id}"
  mount_dir="$scratch/$uid-$gid"
  mkdir -m 1777 "$mount_dir"

  docker_cmd build --target devel --tag "$tag" \
    --build-arg "BASE_IMAGE=$base_image" --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg "APT_MIRROR_UBUNTU=${APT_MIRROR_UBUNTU:-archive.ubuntu.com}" \
    --build-arg USER_NAME=uidcheck --build-arg USER_GROUP=uidcheck \
    --build-arg "USER_UID=$uid" --build-arg "USER_GID=$gid" .
  docker_cmd image inspect --format "Image size ($tag): {{.Size}} bytes" "$tag"
  docker_cmd run --rm --name "$name" --label "owner=$label" \
    --env NVIDIA_VISIBLE_DEVICES=void \
    --mount "type=bind,src=$mount_dir,dst=/mnt/uid-matrix" \
    "$tag" bash -euxo pipefail -c "$probe" uid-matrix "$uid" "$gid"
  name=
  if ! "$dry_run"; then
    owner=$(stat -c '%u:%g' "$mount_dir/created")
    printf 'Host file owner for %s: %s\n' "$pair" "$owner"
    [[ "$owner" == "$pair" && "$(<"$mount_dir/created")" == "$pair" ]]
  fi
  docker_cmd image rm "$tag"
  tag=
done
