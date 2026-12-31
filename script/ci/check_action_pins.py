import re
import sys
from pathlib import Path

import yaml


REMOTE = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-fA-F]{40}")
VERSION = re.compile(r"[ \t]+# v[0-9]+\.[0-9]+\.[0-9]+(?:-[\w.-]+)?[ \t]*")
DOCKER = re.compile(r"docker://[^@\s]+@sha256:[0-9a-fA-F]{64}")


def references(node):
    if isinstance(node, yaml.MappingNode):
        for key, value in node.value:
            if key.value == "uses":
                yield key, value
            else:
                yield from references(value)
    elif isinstance(node, yaml.SequenceNode):
        for item in node.value:
            yield from references(item)


def valid(node, source):
    if not isinstance(node, yaml.ScalarNode):
        return False
    ref = node.value
    if ref.startswith("./") or DOCKER.fullmatch(ref):
        return True
    suffix = source[node.end_mark.index:].partition("\n")[0]
    return REMOTE.fullmatch(ref) and VERSION.fullmatch(suffix)


def main():
    github = Path(".github")
    workflows = (github / "workflows").glob("*.y*ml")
    actions = (github / "actions").rglob("*.y*ml")
    failed = False
    for path in sorted([*workflows, *actions]):
        if ".base" in path.parts:
            continue
        source = path.read_text(encoding="utf-8")
        for key, value in references(yaml.compose(source, Loader=yaml.SafeLoader)):
            if not valid(value, source):
                print(f"{path}:{key.start_mark.line + 1}: expected uses: "
                      "owner/repo@<40 hex> # vX.Y.Z, ./local or docker://image@sha256:<64 hex>",
                      file=sys.stderr)
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
