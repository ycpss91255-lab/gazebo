set -euo pipefail
image=${1:?}
tag="$image:$GITHUB_REF_NAME"
notes="$RUNNER_TEMP/release-notes.md"
gh release view "$GITHUB_REF_NAME" --json body --jq .body > "$notes"
docker push "$tag" | tee "$RUNNER_TEMP/push.log"
pushed=$(awk '/digest: sha256:/ {print $3}' "$RUNNER_TEMP/push.log")
digest=$(docker buildx imagetools inspect "$tag" --format '{{.Manifest.Digest}}')
if [[ ! "$digest" =~ ^sha256:[0-9a-f]{64}$ || "$digest" != "$pushed" ]]; then
  printf 'Manifest mismatch for %s (push %s, registry %s)\n' "$tag" "$pushed" "$digest" >&2
  exit 1
fi
pin="$image@$digest"
sed -i '/^Gazebo simulator `ghcr\.io\/.*@sha256:[0-9a-f]\{64\}`$/d' "$notes"
printf '\nGazebo simulator `%s`\n' "$pin" | tee -a "$notes" >> "$GITHUB_STEP_SUMMARY"
gh release edit "$GITHUB_REF_NAME" --notes-file "$notes"
echo "sim_image=$pin" >> "$GITHUB_OUTPUT"
