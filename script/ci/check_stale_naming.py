import os
import subprocess


class NotAGitCheckout(RuntimeError):
    pass


def tracked_files(root):
    try:
        result = subprocess.run(
            ["git", "grep", "-Ilz", "-e", "", "--", ".", ":!.base"],
            cwd=root, capture_output=True, check=False,
        )
    except OSError as exc:
        raise NotAGitCheckout(f"could not run git in {root}: {exc}") from exc
    if result.returncode not in (0, 1):
        raise NotAGitCheckout(f"git grep failed in {root}: {os.fsdecode(result.stderr).strip()}")
    return [os.fsdecode(path) for path in result.stdout.split(b"\0") if path]
