import json
import re
import shlex
import sys
from pathlib import Path

BASELINE = Path("config/upstream-versions.json")
DIGEST = r"sha256:[0-9a-f]{64}"
IMAGE = re.compile(r"[\w./-]+(?::\d+/[\w./-]+)?:[\w.-]+")
COMPOSE_OUTPUT = re.compile(
    r"\$\{DOCKER_HUB_USER:-local\}/[a-z0-9][a-z0-9._-]*:"
    r"(?:devel|gui|headless|stream|test-tools-stage|test)")
LOCAL_GAZEBO = re.compile(r"gazebo:(?:%s)" % "|".join(map(re.escape, (
    "", "headless-ci", "issue-60-headless", "devel", "gui", "headless", "stream", "test",
    "$name", "$name-bridge", "${container}", "$project-ros-$$", "demo-stream-",
    "demo-stream-$suffix", "jazzy-", "jazzy-$$-$RANDOM"))))
FLAGS = {"--rm", "--init", "--privileged", "--read-only", "--interactive", "--tty",
         "--detach", "--quiet", "--all-tags", "--disable-content-trust", "--sig-proxy"}


def sources(root):
    for path in root.rglob("*"):
        parts = path.relative_to(root).parts
        if parts[0] in {".base", ".git", "doc"} or not path.is_file() or path.is_symlink():
            continue
        if (path.name.startswith("Dockerfile") or path.name.endswith(".Dockerfile")
                or (parts[0] == "script" and path.suffix == ".sh")
                or (path.suffix in {".yaml", ".yml"} and
                    ("compose" in path.name or parts[:2] == (".github", "workflows")))):
            yield path


def docker_image(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    for token in lexer:
        if re.fullmatch(r"\$\{\w+\[@\]\}", token):
            continue
        if not token.startswith("-"):
            return token
        if "=" in token or token in FLAGS or re.fullmatch("-[ditq]+", token):
            continue
        next(lexer, None)
    raise ValueError("missing Docker image")


def resolve(ref, variables):
    seen = set()
    while ref not in seen:
        seen.add(ref)
        if default := re.fullmatch(r"\$\{\w+:?[-=](.*)\}", ref):
            ref = default[1]
        elif variable := re.fullmatch(r"\$(?:\{(\w+)\}|(\w+))", ref):
            ref = variables.get(variable[1] or variable[2], ref)
        else:
            break
    return ref


def references(path):
    variables = {}
    stages = {"scratch"}
    lines = path.read_text().splitlines()
    continued = ""
    for number, line in enumerate(lines, 1):
        line = continued + line.strip()
        continued = ""
        if line.endswith("\\"):
            continued = line[:-1] + " "
            continue
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"\$\{\{ (?:needs\.changes|steps\.pins)\.outputs\.(BASE_IMAGE|TEST_TOOLS_IMAGE) \}\}", r"$\1", line)
        assignment = re.match(r"""(?:ARG |export |local )?(\w+)=(?:"([^"]*)"|'([^']*)'|(\S+))""", line)
        if assignment:
            variables[assignment[1]] = assignment[2] or assignment[3] or assignment[4] or ""
        refs = re.findall(r"\b(?:\w+_IMAGE|IMAGE)\s*(?:=|:\s+)['\"]?([^\s'\"]+)", line)
        refs += re.findall(r"\$\{(?:\w+_IMAGE|IMAGE):?[-=]['\"]?([^\s'\"}$]+)", line)
        if match := re.match(r"(?:- )?(?:image|container):\s*['\"]?([^\s'\"]+)", line):
            refs.append(match[1])
        if match := re.match(r"""(?:- )?uses:\s*['"]?docker://([^\s'"]+)""", line):
            refs.append(match[1])
        if "Dockerfile" in path.name and (match := re.match(r"FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", line, re.I)):
            ref = match[1]
            if ref not in stages:
                refs.append(ref)
            if match[2]:
                stages.add(match[2])
        for match in re.finditer(r"\b(?:docker|docker_cmd|viewer_docker)\s+(?:run|pull|create)\s+", line):
            try:
                ref = docker_image(line[match.end():])
            except ValueError as error:
                raise ValueError(f"{path}:{number}: {error}") from error
            refs.append(ref)
        for ref in refs:
            ref = resolve(ref, variables)
            if not ref or LOCAL_GAZEBO.fullmatch(ref) or ref in {
                "scratch", "gazebo-uid-matrix:${uid}-${gid}-${run_id,,}",
                "gazebo-web-viewer:gazebo-demo-$suffix", "${run_id}:gui", "${run_id}:test",
                "$image:$GITHUB_REF_NAME", "$(<$state/bridge-image)",
            }:
                continue
            if not line.upper().startswith("FROM ") and re.fullmatch(r"\$\w+|\$\{\w+(?::?\?.*)?\}", ref):
                continue
            yield number, ref


def check(root):
    images = json.loads((root / BASELINE).read_text())["images"]
    allowed = {f"{name}@{digest}" for name, digest in images.items()
               if IMAGE.fullmatch(name) and re.fullmatch(DIGEST, digest)}
    if len(allowed) != len(images):
        raise ValueError(f"Invalid image pin in {BASELINE}")
    errors = []
    for path in sources(root):
        for number, ref in references(path):
            if path == root / "compose.yaml" and COMPOSE_OUTPUT.fullmatch(ref):
                continue
            if ref not in allowed:
                errors.append(f"{path}:{number}: {ref} requires name:tag@sha256:<digest> from {BASELINE}")
    if errors:
        raise ValueError("\n".join(errors))


if __name__ == "__main__":
    try:
        check(Path("."))
        if Path("Dockerfile").exists():
            content = Path("Dockerfile").read_text()
            for key, value in re.findall(r"^ARG (BASE_IMAGE|TEST_TOOLS_IMAGE)=(\S+)$", content, re.M):
                print(f"{key}=" + value.strip("\"'"))
    except ValueError as error:
        sys.exit(str(error))
