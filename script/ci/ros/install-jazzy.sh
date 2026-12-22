#!/usr/bin/env bash
set -euo pipefail
[[ ${ROS_APT_SNAPSHOT:?} =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || { echo "Invalid Jazzy snapshot date" >&2; exit 1; }
rm -f /etc/apt/sources.list.d/ros2.sources
printf '%s\n' "deb [signed-by=/etc/apt/keyrings/ros-snapshot.asc] http://snapshots.ros.org/jazzy/$ROS_APT_SNAPSHOT/ubuntu noble main" > /etc/apt/sources.list.d/ros-snapshot.list
apt-get update --error-on=any -qq
check_versions() {
    python3 - <<'PY'
import os
import subprocess

date = os.environ["ROS_APT_SNAPSHOT"]
source = f"http://snapshots.ros.org/jazzy/{date}/ubuntu"
rows = subprocess.check_output(["dpkg-query", "-W", "ros-jazzy-*"], text=True)
installed = dict(row.split() for row in rows.splitlines() if row.strip().count("\t"))
available = {}
for row in subprocess.check_output(["apt-cache", "madison", *installed], text=True).splitlines():
    name, version, repo = map(str.strip, row.split("|"))
    if repo.split()[0] == source:
        available[name] = version
for name, version in installed.items():
    if available.get(name) != version:
        raise SystemExit(f"Jazzy snapshot {date} mismatch: {name} installed {version}, expected {available.get(name, 'missing')}")
PY
}
check_versions
apt-get install -y -qq --no-install-recommends "$@"
apt-get check
check_versions
rm -rf /var/lib/apt/lists/*
