"""Player path: unzip with the step-1 flag, pull the queries out with tshark, and
for each zone that receives base32-looking labels, dedup retransmits by
transaction id, sort by it, base32-decode and XOR with the step-1 payload label.
Only the real exfil zone decodes to a CSV holding the flag."""
from __future__ import annotations

import base64
import binascii
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

_B32 = re.compile(r"[a-z2-7]{20,63}")


def _queries(capture: Path) -> list[tuple[int, str]]:
    out = subprocess.run(
        ["tshark", "-r", str(capture), "-Y", "dns.flags.response == 0",
         "-T", "fields", "-e", "dns.id", "-e", "dns.qry.name"],
        check=True, capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        txid, _, name = line.partition("\t")
        rows.append((int(txid, 16), name))
    return rows


def solve(files: list[Path], known: dict[str, str]) -> str:
    prefix = known["_prefix"]
    step1 = known["patient_zero"]
    key = step1[len(prefix) + 1:-1].split("_")[1].encode()
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(next(Path(f) for f in files if f.suffix == ".zip")) as zf:
            capture = Path(zf.extract("leak.pcapng", tmp, pwd=step1.encode()))
        queries = _queries(capture)

    zones: dict[str, dict[int, str]] = {}
    for txid, name in queries:
        head, _, zone = name.partition(".")
        if _B32.fullmatch(head):
            zones.setdefault(zone, {}).setdefault(txid, head)
    flag = re.compile(re.escape(prefix) + r"\{[a-z0-9_]+\}")
    for chunks in zones.values():
        text = "".join(chunks[i] for i in sorted(chunks)).upper()
        try:
            data = base64.b32decode(text + "=" * (-len(text) % 8))
        except binascii.Error:
            continue
        plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(data)).decode("latin-1")
        m = flag.search(plain)
        if m:
            return m.group(0)
    raise ValueError("no zone decoded to a flag")
