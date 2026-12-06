#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

out="$PWD/.demo-artifacts"
mkdir -p "$out"
capture="$(mktemp -d "$out/.capture.XXXXXX")"
trap 'rm -rf -- "$capture"' EXIT
rm -f -- "$out/demo.mp4" "$out/demo.gif"
bash script/ci/record_pendulum.sh "$capture"

media() {
  local tool="$1"
  shift
  if command -v "$tool" >/dev/null; then
    "$tool" "$@"
  else
    docker run --rm --label owner=gazebo-ci --mount "type=bind,source=$capture,target=/media" --workdir /media \
      --entrypoint "$tool" \
      jrottenberg/ffmpeg:7.1-ubuntu@sha256:292a972c60356abd651d9a4f9c808c13e7473f65ad400b7eb99215f4e571931d "$@"
  fi
}

(
  cd "$capture"
  # Playwright records from page creation. Keep the last ten seconds, after scene-ready.
  media ffmpeg -hide_banner -loglevel error -sseof -10 -i demo.webm -an \
    -vf 'scale=640:-2,fps=24' -c:v libx264 -crf 24 -pix_fmt yuv420p \
    -movflags +faststart demo.mp4
  media ffmpeg -hide_banner -loglevel error -i demo.mp4 \
    -filter_complex_threads 1 \
    -filter_complex 'fps=10,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer' \
    -loop 0 demo.gif

  for spec in 'demo.mp4 9500000' 'demo.gif 5000000'; do
    read -r file limit <<< "$spec"
    size="$(wc -c < "$file")"
    duration="$(media ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$file")"
    distinct="$(media ffmpeg -v error -i "$file" -f framemd5 - | awk '!/^#/ {print $NF}' | sort -u | wc -l)"
    [[ "$size" -gt 0 && "$size" -le "$limit" && "$distinct" -gt 1 ]] ||
      { echo "Invalid $file ($size bytes, $distinct distinct frames)" >&2; exit 1; }
    awk -v duration="$duration" 'BEGIN {exit !(duration >= 9 && duration <= 11)}'
    printf '%s: %s bytes, %s seconds, %s distinct frames\n' "$file" "$size" "$duration" "$distinct"
  done
)
mv -- "$capture/demo.mp4" "$capture/demo.gif" "$out/"
