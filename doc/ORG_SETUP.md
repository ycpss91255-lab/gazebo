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

The ROS 2 and Jazzy topics describe the client examples. The simulator image contains no ROS installation.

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

Follow the [local PR recording checklist](test/TEST.md#pr-demo-recording).
Automatic PR video attachment is deferred to
[issue #2](https://github.com/ycpss91255-lab/gazebo/issues/2).
