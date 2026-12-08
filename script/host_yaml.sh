#!/usr/bin/env bash
# Read the nested block scalars used by config/host.yaml.example.
# Values are data and must never be sourced as shell code.
_host_scalar() {
  local file="$1" path="$2"
  [[ -e "$file" ]] || return 0
  [[ -f "$file" && -r "$file" ]] || {
    printf '[host.yaml] Cannot read %s\n' "$file" >&2
    return 1
  }
  awk -v path="$path" '
    /^[[:space:]]*(#|$)/ { next }
    /^[ ]*[[:alnum:]_]+:/ {
      indent = match($0, /[^ ]/) - 1
      while (depth && indent <= level[depth]) depth--
      key = substr($0, indent + 1)
      sub(/:.*/, "", key)
      full = depth ? parent[depth] "." key : key
      value = substr($0, indent + length(key) + 2)
      sub(/^[[:space:]]+/, "", value)
      sub(/[[:space:]]+#.*$/, "", value)
      sub(/^#.*/, "", value)
      sub(/[[:space:]]+$/, "", value)
      if (full == path) {
        quote = substr(value, 1, 1)
        if ((quote == "\"" || quote == sprintf("%c", 39)) &&
            substr(value, length(value)) == quote && length(value) >= 2)
          value = substr(value, 2, length(value) - 2)
        print value
        exit
      }
      if (value == "") {
        level[++depth] = indent
        parent[depth] = full
      }
    }
  ' "$file"
}

_valid_port() { [[ "$1" =~ ^[1-9][0-9]{0,4}$ ]] && (( $1 <= 65535 )); }
_valid_posint() { [[ "$1" =~ ^[1-9][0-9]{0,5}$ ]]; }
_valid_key() { [[ "$1" =~ ^[A-Za-z0-9._~-]{1,256}$ ]]; }
_valid_host() { [[ "$1" =~ ^[A-Za-z0-9.-]+$ ]]; }
_valid_engine() { [[ "$1" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]]; }

_host_resolve() {
  local file="$1" path="$2" validator="$3" value
  value=$(_host_scalar "$file" "$path") || return
  [[ -n "$value" ]] || return 0
  if ! "$validator" "$value"; then
    printf '[host.yaml] Invalid %s in %s\n' "$path" "$file" >&2
    return 1
  fi
  printf '%s' "$value"
}

resolve_public_ip() {
  local misplaced
  misplaced=$(_host_scalar "$1" public_ip) || return
  if [[ -n "$misplaced" ]]; then
    printf '[host.yaml] public_ip belongs under network\n' >&2
    return 1
  fi
  _host_resolve "$1" network.public_ip _valid_host
}
resolve_port() { _host_resolve "$1" "stream.ports.$2" _valid_port; }
resolve_physics_engine() { _host_resolve "$1" physics_engine _valid_engine; }

host_stream_settings() {
  local file="$1" port hz auth engine
  port=$(resolve_port "$file" ws) || return
  hz=$(_host_resolve "$file" stream.publication_hz _valid_posint) || return
  auth=$(_host_resolve "$file" stream.auth_key _valid_key) || return
  engine=$(resolve_physics_engine "$file") || return
  printf 'GZ_WS_PORT=%s\nGZ_WS_PUBLICATION_HZ=%s\nGZ_WS_AUTH_KEY=%s\nGZ_PHYSICS_ENGINE=%s\n' \
    "$port" "$hz" "$auth" "$engine"
}
