#!/usr/bin/env bash
# Resolve the same Compose identity in the post-run and post-stop hooks.
viewer_identity() {
  local root="$1" line default_project suffix=''
  user_name=${USER_NAME:-}
  image_name=${IMAGE_NAME:-gazebo}
  project_name=${PROJECT_NAME:-}
  local hub=${DOCKER_HUB_USER:-local}
  if [[ -f "$root/.env.generated" ]]; then
    while IFS= read -r line; do
      case "$line" in
        USER_NAME=*) user_name=${line#*=} ;;
        IMAGE_NAME=*) image_name=${line#*=} ;;
        PROJECT_NAME=*) project_name=${line#*=} ;;
        DOCKER_HUB_USER=*) hub=${line#*=} ;;
      esac
    done < "$root/.env.generated"
  fi
  default_project="$hub-$image_name"
  project_name=${project_name:-$default_project}
  if [[ "$project_name" != "$default_project" ]]; then
    suffix="-${project_name#"$default_project-"}"
  fi
  viewer_name="${user_name:-$(id -un)}-$image_name-viewer$suffix"
}

viewer_docker() {
  if [[ ${POST_RUN_DRYRUN:-0} == 1 ]]; then
    printf 'docker'
    printf ' %s' "$@"
    printf '\n'
  else
    docker "$@"
  fi
}

viewer_remove() {
  local ids
  if [[ ${POST_RUN_DRYRUN:-0} != 1 ]]; then
    ids=$(docker ps -aq --filter "name=^/${viewer_name}$" \
      --filter "label=org.gazebo.viewer.project=$project_name") || return
    [[ -n "$ids" ]] || return 0
    docker rm -f "$viewer_name" >/dev/null
    return
  fi
  viewer_docker rm -f "$viewer_name"
}
