"""Player path: known-plaintext attack on ZipCrypto with bkcrack, using the public logo."""
from __future__ import annotations

import re
import subprocess
import tempfile
import zlib
from pathlib import Path


def _run(*args: str) -> str:
    return subprocess.run(["bkcrack", *args], check=True, capture_output=True, text=True).stdout


def solve(files: list[Path], known: dict[str, str]) -> str:
    archive = next(Path(f) for f in files if f.suffix == ".zip")
    logo = next(Path(f) for f in files if f.suffix == ".png")
    out = _run("-C", str(archive), "-c", "pretzel-logo.png", "-p", str(logo))
    keys = re.findall(r"^([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{8})$", out, re.M)[-1]
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "flag.deflate"
        _run("-C", str(archive), "-k", *keys, "-c", "flag.txt", "-d", str(raw))
        text = zlib.decompress(raw.read_bytes(), -15).decode()
    return text.strip()
