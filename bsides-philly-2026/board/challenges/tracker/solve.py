"""Player path: list unreachable commits with real git, keep the one whose key validates."""
from __future__ import annotations

import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from .src.keys import is_valid_key

_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent",
        "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
_MSG = re.compile(r"rotate leaked key (spw_live_[0-9a-f]{32}); flag (\S+)")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], env=_ENV, check=True,
                          capture_output=True, text=True).stdout


def solve(files: list[Path], known: dict[str, str]) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(files[0]) as tf:
            tf.extractall(tmp, filter="data")
        repo = Path(tmp) / "tracker"
        out = _git(repo, "fsck", "--unreachable", "--no-reflogs", "--no-progress")
        for line in out.splitlines():
            if not line.startswith("unreachable commit"):
                continue
            m = _MSG.search(_git(repo, "cat-file", "-p", line.split()[-1]))
            if m and is_valid_key(m.group(1)):
                return m.group(2)
    raise LookupError("no valid key in any unreachable commit")
