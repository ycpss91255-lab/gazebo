import argparse
import gzip
import hashlib
import json
import re
import subprocess
import tempfile
from functools import cmp_to_key
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen

import image_pins


ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "config/upstream-versions.json"
TAG = "jazzy-desktop-full"
TAGS_URL = "https://hub.docker.com/v2/namespaces/osrf/repositories/ros/tags"
SNAPSHOTS = "http://snapshots.ros.org/jazzy"
APT_INDEXES = {
    "https://packages.osrfoundation.org/gazebo/ubuntu-stable": ("gz-harmonic", "libgz-sim8"),
    "https://repo.ros2.org/ubuntu/main": ("ros-jazzy-ros-gz",),
}
ISSUE_TITLE = "Track ROS Jazzy and Gazebo Harmonic upstream updates"
MARKER = "<!-- gazebo-upstream-versions -->"
MATCH_MESSAGE = "Upstream versions match the Dockerfile pins and reviewed baseline."
DIGEST = image_pins.DIGEST
VERSION = r"[0-9][a-zA-Z0-9.+:~\-]*"


def download(url):
    with urlopen(url, timeout=45) as response:
        return response.read()


def image_tags():
    url = TAGS_URL + "?" + urlencode({"name": TAG, "page_size": 100})
    pages = set()
    tags = {}
    while url:
        parsed = urlparse(url)
        if url in pages or parsed.netloc != "hub.docker.com" or (
            parsed.scheme + "://" + parsed.netloc + parsed.path != TAGS_URL
        ):
            raise ValueError("Invalid Docker Hub tag pagination")
        pages.add(url)
        payload = json.loads(download(url))
        for record in payload["results"]:
            tag = record["name"]
            if not re.fullmatch(rf"{TAG}(?:-[a-z0-9][a-z0-9_.-]*)?", tag):
                continue
            digest = record["digest"]
            if not re.fullmatch(DIGEST, digest):
                raise ValueError(f"Invalid digest for {tag}")
            tags[tag] = digest
        url = payload["next"]
    if TAG not in tags:
        raise ValueError(f"Docker Hub returned no {TAG} tag")
    return tags


def compare_versions(left, right):
    result = subprocess.run(["dpkg", "--compare-versions", left, "gt", right], check=False)
    if result.returncode > 1:
        raise subprocess.CalledProcessError(result.returncode, result.args)
    if result.returncode == 0:
        return 1
    result = subprocess.run(["dpkg", "--compare-versions", left, "lt", right], check=False)
    if result.returncode > 1:
        raise subprocess.CalledProcessError(result.returncode, result.args)
    return -1 if result.returncode == 0 else 0


def apt_versions(index, packages):
    candidates = {name: set() for name in packages}
    for stanza in index.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in stanza.splitlines()
                      if not line.startswith((" ", "\t")) and ": " in line)
        name = fields.get("Package")
        if name in candidates:
            version = fields["Version"]
            if not re.fullmatch(VERSION, version):
                raise ValueError(f"Invalid apt version for {name}")
            candidates[name].add(version)
    missing = [name for name, versions in candidates.items() if not versions]
    if missing:
        raise ValueError("Missing apt packages: " + ", ".join(missing))
    return {name: max(sorted(versions), key=cmp_to_key(compare_versions))
            for name, versions in candidates.items()}


def inspect_image(name):
    output = command("docker", "buildx", "imagetools", "inspect", name)
    match = re.search(rf"^Digest:\s+({DIGEST})$", output, re.M)
    if not match:
        raise ValueError(f"Missing registry digest for {name}")
    return match[1]


def snapshot_index(date):
    url = f"{SNAPSHOTS}/{date}/ubuntu/dists/noble"
    with tempfile.TemporaryDirectory() as tmp:
        keyring = Path(tmp) / "snapshot.gpg"
        command("gpg", "--batch", "--dearmor", "--output", keyring,
                ROOT / "script/ci/ros/snapshot.asc")
        release = Path(tmp) / "InRelease"
        release.write_bytes(download(url + "/InRelease"))
        metadata = command("gpgv", "--keyring", keyring, "--output", "-", release)
    path = "main/binary-amd64/Packages.gz"
    index = download(f"{url}/{path}")
    checksum = hashlib.sha256(index).hexdigest()
    if (f"Label: jazzy/{date}/ubuntu noble" not in metadata.splitlines()
            or not re.search(rf"^ +{checksum} +{len(index)} +{re.escape(path)}$", metadata, re.M)):
        raise ValueError(f"Invalid signed Jazzy index for {date}")
    return gzip.decompress(index).decode()


def matching_snapshot(digest):
    output = command("docker", "run", "--rm", "--label", "owner=gazebo-ci",
                     f"ros:jazzy@{digest}", "dpkg-query", "-W", "ros-jazzy-*")
    installed = dict(row.split() for row in output.splitlines() if len(row.split()) == 2)
    if not {"ros-jazzy-rcl", "ros-jazzy-rclcpp", "ros-jazzy-rmw"} <= installed.keys():
        raise ValueError("Incomplete Jazzy base package list")
    dates = set(re.findall(r'href="(\d{4}-\d{2}-\d{2})/"', download(SNAPSHOTS + "/").decode()))
    builds = re.findall(r"noble\.(\d{8})\.", output)
    for date in sorted(dates, reverse=True):
        if builds and date.replace("-", "") < max(builds):
            break
        index = snapshot_index(date)
        if installed.keys() <= set(re.findall(r"^Package: (\S+)$", index, re.M)):
            if apt_versions(index, installed) == installed:
                return date
    raise ValueError(f"No matching Jazzy apt snapshot for ros:jazzy@{digest}")


def update_images(root, images):
    path = root / image_pins.BASELINE
    baseline = json.loads(path.read_text())
    old = baseline["images"]
    if old.keys() != images.keys() or any(not re.fullmatch(DIGEST, d) for d in images.values()):
        raise ValueError("Invalid registry update")
    image_pins.check(root)
    if old.get("ros:jazzy") != images.get("ros:jazzy"):
        previous = baseline["ros_apt_snapshot"]["jazzy"]
        date = matching_snapshot(images["ros:jazzy"])
        dockerfile = root / "script/ci/ros/Dockerfile"
        pin = f"ARG ROS_APT_SNAPSHOT={previous}"
        if pin not in dockerfile.read_text().splitlines():
            raise ValueError("Jazzy snapshot differs from baseline")
        dockerfile.write_text(dockerfile.read_text().replace(pin, f"ARG ROS_APT_SNAPSHOT={date}"))
        baseline["ros_apt_snapshot"]["jazzy"] = date
    for source in image_pins.sources(root):
        original = updated = source.read_text()
        for tag, digest in images.items():
            updated = updated.replace(f"{tag}@{old[tag]}", f"{tag}@{digest}")
        if updated != original:
            source.write_text(updated)
    baseline["images"] = images
    path.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n")
    image_pins.check(root)


def observe():
    tags = image_tags()
    packages = {}
    for repository, names in APT_INDEXES.items():
        url = repository + "/dists/noble/main/binary-amd64/Packages.gz"
        index = gzip.decompress(download(url)).decode()
        packages.update(apt_versions(index, names))
    images = {name: inspect_image(name) for name in json.loads(BASELINE.read_text())["images"]}
    return {"tags": tags, "packages": packages, "images": images}


def read_current(dockerfile):
    current = json.loads(BASELINE.read_text())
    content = "\n".join(line for line in dockerfile.read_text().splitlines()
                        if not line.lstrip().startswith("#"))
    [base] = re.findall(r"^\s*ARG\s+BASE_IMAGE\s*=\s*(\S+)\s*$", content, re.M)
    image = re.fullmatch(rf"(?:(?:docker\.io|index\.docker\.io)/)?osrf/ros:{TAG}"
                         rf"(?:@({DIGEST}))?", base.strip("\"'"))
    if image is None and base.strip("\"'") != f"ubuntu:24.04@{current['images']['ubuntu:24.04']}":
        raise ValueError(f"Dockerfile BASE_IMAGE must use ubuntu:24.04 or osrf/ros:{TAG}")
    if image and image[1]:
        current["tags"][TAG] = image[1]
    package_text = content.replace("${ROS_DISTRO}", "jazzy").replace("$ROS_DISTRO", "jazzy")
    for name in current["packages"]:
        pins = set(re.findall(rf"(?<![\w.+-]){re.escape(name)}=({VERSION})(?=[\s\"']|$)",
                              package_text))
        if len(pins) > 1:
            raise ValueError(f"Conflicting Dockerfile pins for {name}")
        if pins:
            current["packages"][name] = pins.pop()
    return current


def render_changes(current, observed):
    rows = []
    for group in ("tags", "packages", "images"):
        before, after = current.get(group, {}), observed.get(group, {})
        for key in sorted(before.keys() | after.keys()):
            if before.get(key) != after.get(key):
                name = f"osrf/ros:{key}" if group == "tags" else key
                old = f"`{before[key]}`" if key in before else "—"
                new = f"`{after[key]}`" if key in after else "—"
                rows.append(f"| `{name}` | {old} | {new} |")
    if not rows:
        return ""
    return "\n".join([
        MARKER,
        "Upstream versions differ from the Dockerfile pins or the reviewed baseline.",
        "",
        "| Upstream reference | Current | Observed |",
        "| --- | --- | --- |",
        *rows,
        "",
        "The simulator uses OSRF Noble amd64 packages. ROS vendor",
        "libraries are tracked for comparison. The ROS Noble amd64 index supplies",
        "`ros-jazzy-ros-gz`.",
        "",
        "Review the image digest PR and update the package and ROS tag baseline separately.",
        "Review any Dockerfile pin separately.",
        "",
    ])


def command(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, text=True).stdout


def publish(body):
    pages = json.loads(command("gh", "api", "--paginate", "--slurp",
                               "repos/{owner}/{repo}/issues?state=all&per_page=100"))
    matches = [issue for page in pages for issue in page
               if "pull_request" not in issue
               and issue["user"]["login"] == "github-actions[bot]"
               and (issue["title"] == ISSUE_TITLE or MARKER in (issue["body"] or ""))]
    if len(matches) > 1:
        raise ValueError("Multiple bot tracking issues already exist")
    if not body and not matches:
        return
    endpoint = "repos/{owner}/{repo}/issues"
    method = "POST"
    payload = {"title": ISSUE_TITLE, "body": body}
    if matches:
        [issue] = matches
        payload = {"body": body, "state": "open"}
        if not body:
            payload = {"body": f"{MARKER}\n{MATCH_MESSAGE}\n",
                       "state": "closed", "state_reason": "completed"}
        same_body = (issue["body"] or "").rstrip() == payload["body"].rstrip()
        if same_body and (body or issue["state"] == "closed"):
            print(f"Tracking issue #{issue['number']} is current.")
            return
        endpoint += f"/{issue['number']}"
        method = "PATCH"
    with tempfile.TemporaryDirectory() as tmp:
        body_file = Path(tmp) / "issue.json"
        body_file.write_text(json.dumps(payload))
        response = command("gh", "api", "--method", method, endpoint,
                           "--input", str(body_file), "--jq", ".html_url")
        print(response.strip())


def main():
    parser = argparse.ArgumentParser(description="Track upstream ROS and Gazebo versions.")
    run = parser.add_subparsers(dest="command", required=True).add_parser("run")
    run.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        current = read_current(ROOT / "Dockerfile")
        observed = observe()
        body = render_changes(current, observed)
        if args.dry_run:
            print(json.dumps(observed, indent=2, sort_keys=True))
        if not body:
            print(MATCH_MESSAGE)
        elif args.dry_run:
            print(ISSUE_TITLE)
            print(body, end="")
        if not args.dry_run:
            if current.get("images") != observed.get("images"):
                update_images(ROOT, observed["images"])
            publish(body)
    except (OSError, ValueError, LookupError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Upstream version check failed: {error}\n")


if __name__ == "__main__":
    main()
