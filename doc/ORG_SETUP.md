# Organization setup

## Repository merge settings

Run these commands as a repository administrator after the repository exists.

```bash
gh api --method PATCH repos/ycpss91255-lab/gazebo \
  -F allow_squash_merge=false \
  -F allow_rebase_merge=false \
  -F allow_merge_commit=true \
  -F allow_auto_merge=true \
  -F delete_branch_on_merge=true
gh api repos/ycpss91255-lab/gazebo \
  --jq '{allow_squash_merge, allow_rebase_merge, allow_merge_commit, allow_auto_merge, delete_branch_on_merge}'
```

## Main merge queue

Add this entry under `repos:` in the organization’s `.github/rulesets.yaml`.
It uses the shared `main merge queue` template and the same check and merge
method as the `base` entry.

```yaml
  gazebo:
    merge_method: MERGE
    required_checks: [ci-rollup]
    allowed_merge_methods: [merge]
    review_thread_resolution: true
```

From the organization’s `.github` checkout, validate and synchronize the rule.

```bash
bash script/sync-rulesets.sh --validate
bash script/sync-rulesets.sh --dry-run --repo gazebo
bash script/sync-rulesets.sh --apply --repo gazebo
```

The dry run reports configuration drift with a nonzero exit status.

## Topics

Proposed entry under `repos:` in `.github/topics.yaml`, using its existing
allowed topics.

```yaml
  gazebo:
    [environment, docker, ros2, jazzy, simulator]
```

## Release tags

Apply this repository ruleset after a successful main build has produced
the base build worker’s `call-docker-build / docker-build` check.
The tag ruleset uses the GitHub Actions integration ID from the organization’s
merge queue template. Tag a commit that already has the required check.
For an existing ruleset with this name, update it with
`gh api --method PUT repos/ycpss91255-lab/gazebo/rulesets/RULESET_ID --input -`
and the same JSON payload. See the [ruleset API](https://docs.github.com/en/rest/repos/rules#create-a-repository-ruleset).

```bash
gh api --method POST repos/ycpss91255-lab/gazebo/rulesets --input - <<'JSON'
{
  "name": "Require CI for release tags",
  "target": "tag",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {
    "ref_name": {
      "include": ["refs/tags/v*"],
      "exclude": []
    }
  },
  "rules": [
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [
          {
            "context": "call-docker-build / docker-build",
            "integration_id": 15368
          }
        ]
      }
    }
  ]
}
JSON
```

## PR demo video

Publish the viewer runtime before enabling the required PR check. Replace
`FIRST_RELEASE_VERSION` in `script/ci/record_pendulum.sh` with the published
version of `ghcr.io/ycpss91255-lab/gazebo_web_viewer`, or set the repository
variable `DEMO_VIEWER_IMAGE` to the version-pinned image. The package must
allow pulls from the runner. The job fails with a setup message while the pin
is a placeholder and reports Docker’s error if the image cannot be pulled.

The `demo-video` job uses GitHub CLI 2.99.0 or newer and
`gh pr comment --attach` to maintain one marked comment with the inline MP4.
It uses the workflow token by default and selects `DEMO_VIDEO_TOKEN` when
that secret is configured. Workflow-token compatibility with attachments
must be confirmed on GitHub. If GitHub rejects the workflow token, configure
a classic personal access token with write access to this repository as
`DEMO_VIDEO_TOKEN`. Use the same token identity for subsequent updates to
its marked comment. Attachment errors fail the job and the PR rollup.
See the [GitHub CLI comment options](https://cli.github.com/manual/gh_pr_comment).
