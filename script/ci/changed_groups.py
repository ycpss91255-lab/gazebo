#!/usr/bin/env python3
import argparse
import os
import subprocess
import sys

from scope_groups import GROUPS, classify


def select(event, paths):
    if event != "pull_request":
        return list(GROUPS)
    chosen = {"docs"}
    for path in paths:
        if path:
            chosen.update(classify(path))
    return [group for group in GROUPS if group in chosen]


def outputs(groups):
    return {
        "groups": ",".join(groups),
        **{
            group.replace("-", "_"): str(group in groups).lower()
            for group in GROUPS
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--groups-only", action="store_true")
    args = parser.parse_args()
    event = os.environ["EVENT_NAME"]
    paths = []
    if event == "pull_request":
        if args.stdin:
            changed = sys.stdin.buffer.read()
        else:
            base = os.environ["BASE_SHA"]
            head = os.environ["HEAD_SHA"]
            changed = subprocess.check_output(
                ["git", "diff", "--no-renames", "--name-only", "-z", f"{base}...{head}", "--"],
            )
        paths = os.fsdecode(changed).split("\0")
    result = outputs(select(event, paths))
    if args.groups_only:
        print(result["groups"])
    else:
        for key, value in result.items():
            print(f"{key}={value}")


if __name__ == "__main__":
    main()
