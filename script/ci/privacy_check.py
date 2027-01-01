import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

FAKE_HOME_NAMES = {b"user", b"alice", b"bob", b"runner"}
NEUTRAL_NAMES = FAKE_HOME_NAMES | {b"root", b"ubuntu", b"node"}
PUBLIC_NAMESPACES = {
    b"osrf", b"ros", b"ubuntu", b"local", b"library", b"ycpss91255",
    b"ycpss91255-lab", b"nvidia", b"mcr.microsoft.com", b"jrottenberg",
}
EVIDENCE_NAMESPACES = {
    b"my", b"user", b"claude-verify", b"claude-r4verify", b"codex-r5",
    b"codex-r5sim-679669", b"parity-codex-679669", b"parity-rv-codex",
}
PROJECT_PREFIXES = NEUTRAL_NAMES | {b"local", b"tester", b"gazebo"}
REGISTRIES = {b"docker.io", b"ghcr.io", b"nvcr.io"}
NOREPLY = b"54975526+ycpss91255@users.noreply.github.com"

NAME = rb"[A-Za-z0-9_][A-Za-z0-9_.-]*"
ACCOUNT = rb"[A-Za-z0-9_][A-Za-z0-9_-]*"
SCRATCH = b"/tmp/" b"claude"
HOME = re.compile(rb"/home/(" + ACCOUNT + rb"(?:\.[A-Za-z0-9_-]+)*)")
IMAGE_BANNER = re.compile(
    rb"\bimage\s*/\s*tag\s*:\s*((?:" + NAME + rb"/)+)" + NAME + rb"(?::[\w.-]+)?"
)
IMAGE = re.compile(
    rb"(?<![\w./$@-])((?:" + NAME + rb"/)+)(" + NAME
    + rb")(?::([\w][\w.-]*)|(?<=-[a-f0-9]{8}))(?![\w./-])"
)
IDENTITY = re.compile(
    rb"(?:\b(?:USER|(?!DOCKER_HUB_USER=)[A-Z][A-Z0-9_]*_USER)=|\bgroup=(?=" + ACCOUNT + rb"\s+\(gid=)|"
    rb"\buser\s*:\s*(?=" + ACCOUNT + rb"\s+\(uid=)|"
    rb"\$\{USER_(?:NAME|GROUP)\}\s*=\s*|\b(?:uid|gid)=\d+\(|"
    rb"\b(?:usermod\s+-l|groupmod\s+-n)\s+)[\"']?(" + ACCOUNT + rb")"
)
CHOWN = re.compile(
    rb"(?:--chown=|(?<![-\w])chown\s+(?:-R\s+)?(?=[^\s:]+:))"
    rb"[\"']?(" + ACCOUNT + rb")[\"']?(?::[\"']?(" + ACCOUNT + rb")[\"']?)?"
    rb"(?![\w:$-])"
)
SUDOERS = re.compile(rb"(?<![\w-])(" + ACCOUNT + rb")\s+ALL=\(ALL\)")
PS_USER = re.compile(
    rb"^\s*(" + ACCOUNT + rb")\s+\d+\s+\d+\s+\d+\s+"
    rb"(?:\d{1,2}:\d{2}|[A-Z][a-z]{2}\d{2})\s+\S+\s+\d+:\d{2}:\d{2}\s+"
)
PROJECT = re.compile(
    rb"(?:\b(?:docker\s+)?compose\b[^\r\n]*?\s-p(?:\s+|=)|(?<![\w-])--name(?:\s+|=))"
    rb"[\"']?([\w]+)-[\w.-]+"
)
VIEWER_CONTAINER = re.compile(
    rb"(?<![\w./-])([\w]+)-(?:gazebo|mujoco)(?:-[\w]+)+-(?:viewer|mjv)-[\w-]+"
)
RENAMED_PROJECT = re.compile(rb"\bcompose project renamed: ['\"]([\w]+)-[\w-]+")
HUB_USER = re.compile(rb"\b(?:DOCKER_HUB_USER|hub)=[\"']?(" + ACCOUNT + rb")")
HUB_NAMES = NEUTRAL_NAMES | {b"local", b"parity-codex-679669"}
ACCOUNT_PATTERNS = (IDENTITY, CHOWN, SUDOERS, PS_USER)
PROJECT_PATTERNS = (PROJECT, VIEWER_CONTAINER, RENAMED_PROJECT)
EMAIL = re.compile(
    rb"[A-Za-z0-9.!#$%&*+/?^_`{|}~+-]+@"
    rb"([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w@-]|\.[\w-])"
)
NON_IMAGE = re.compile(
    rb"\bnode:internal/[\w/]+:\d+(?::\d+)?\b|\bno/always/unless-stopped/on-failure/on-failure" rb":N\b"
)
CATEGORIES = ("scratch", "home", "image", "identity", "email")


def private_namespace(prefix):
    namespaces = prefix.rstrip(b"/").split(b"/")
    if namespaces[0] in REGISTRIES and len(namespaces) > 1:
        namespaces = namespaces[1:]
    return namespaces[0] not in PUBLIC_NAMESPACES | EVIDENCE_NAMESPACES


def private_images(line):
    for match in IMAGE.finditer(NON_IMAGE.sub(b" ", line)):
        prefix, name, tag = match.groups()
        if not private_namespace(prefix) or match[0] in {
            b"gzws/gazebo-109:headless", b"gzws/gazebo-109:config-gen",
        }:
            continue
        if tag and re.fullmatch(rb"\d+(?:-\d+)?", tag) and name.endswith(
            (b".example", b".js", b".md", b".mjs", b".py", b".rs", b".run", b".sh", b".ts", b".yaml", b".yml")
        ):
            continue
        yield match


def private_email(match):
    domain = match[1].lower()
    return (
        match[0] != NOREPLY
        and domain not in {b"example.com", b"example.net", b"example.org", b"test"}
        and not domain.endswith(b".test")
    )


def private_identities(line):
    return sum(
        any(name and name not in allowed and not name.isdigit() for name in match.groups())
        for patterns, allowed in (
            (ACCOUNT_PATTERNS, NEUTRAL_NAMES),
            (PROJECT_PATTERNS, PROJECT_PREFIXES),
            ((HUB_USER,), HUB_NAMES),
        )
        for pattern in patterns
        for match in pattern.finditer(line)
    )


def violations(line):
    banners = list(IMAGE_BANNER.finditer(line))
    return {
        "scratch": line.count(SCRATCH),
        "home": sum(match[1] not in FAKE_HOME_NAMES for match in HOME.finditer(line)),
        "image": (
            sum(private_namespace(match[1]) for match in banners)
            + sum(1 for _ in private_images(IMAGE_BANNER.sub(b" ", line)))
        ),
        "identity": private_identities(line),
        "email": sum(private_email(match) for match in EMAIL.finditer(line)),
    }


def main():
    try:
        root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"]).rstrip(b"\n")
        os.chdir(root)
        tracked = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--", ".", ":(exclude).base"]
        )
        totals = Counter()
        for filename in dict.fromkeys(filter(None, tracked.split(b"\0"))):
            path = Path(os.fsdecode(filename))
            if path.is_symlink():
                content = os.fsencode(os.readlink(path))
            else:
                content = path.read_bytes()
            if b"\0" in content:
                records = re.findall(rb"[ -~]{4,}", content)
                location = "string "
            else:
                records = content.splitlines()
                location = ""
            for number, line in enumerate(records, 1):
                for category, count in violations(line).items():
                    if count:
                        totals[category] += count
                        print(f"{path}:{location}{number}: {category} ({count})")
        for category in CATEGORIES:
            print(f"{category}: {totals[category]}")
        return int(bool(totals))
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Privacy check failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
