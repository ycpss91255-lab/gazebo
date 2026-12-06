#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

minimum=2.99.0
version="$(gh --version | awk 'NR == 1 {print $3}')"
if [[ "$(printf '%s\n' "$minimum" "$version" | sort -V | head -n1)" != "$minimum" ]]; then
  echo "GitHub CLI $minimum or newer is required" >&2
  exit 1
fi

out=.demo-artifacts
marker='<!-- demo-video -->'
body="$out/body.md"
trap 'rm -f -- "$body"' EXIT
cat > "$body" <<BODY
$marker
Gazebo Harmonic demo for \`${PR_HEAD_SHA:?}\`. [Workflow run](${GITHUB_SERVER_URL:?}/${GITHUB_REPOSITORY:?}/actions/runs/${GITHUB_RUN_ID:?}).

![Gazebo Harmonic demo](./demo.mp4)
BODY

# The workflow token writes comments as the Actions bot. Limit edits to this marker.
endpoint="repos/$GITHUB_REPOSITORY/issues/${PR_NUMBER:?}/comments"
head="$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER" --jq .head.sha)"
if [[ "$head" != "$PR_HEAD_SHA" ]]; then
  echo 'The pull request head changed before the demo could be attached' >&2
  exit 1
fi
comments="$(gh api --paginate --slurp "$endpoint?per_page=100")"
actor='github-actions[bot]'
if [[ "${DEMO_CUSTOM_TOKEN:-false}" == true ]]; then
  actor="$(gh api user --jq .login)"
fi
marked="$(jq -r --arg actor "$actor" --arg marker "$marker" \
  'add | .[] | select(.user.login == $actor and (.body | startswith($marker))) | .id' <<< "$comments")"
last="$(jq -r --arg actor "$actor" 'add | map(select(.user.login == $actor)) | last | .id // empty' <<< "$comments")"
first_page_last="$(jq -r --arg actor "$actor" '.[0] | map(select(.user.login == $actor)) | last | .id // empty' <<< "$comments")"
args=()
kept=''
if [[ -n "$last" && "$last" == "$first_page_last" ]] && grep -Fxq "$last" <<< "$marked"; then
  args+=(--edit-last)
  kept="$last"
fi

gh pr comment "$PR_NUMBER" --repo "$GITHUB_REPOSITORY" --body-file "$body" \
  --attach "$out/demo.mp4" "${args[@]}"

# If a newer bot comment prevented --edit-last, remove the old demo only after upload succeeds.
for id in $marked; do
  if [[ "$id" != "$kept" ]]; then
    gh api --method DELETE "repos/$GITHUB_REPOSITORY/issues/comments/$id"
  fi
done
