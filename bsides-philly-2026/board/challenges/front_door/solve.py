"""Player path: the IP with a failure storm that ends in a login is the attacker."""
from __future__ import annotations

import gzip
import re
from collections import Counter
from pathlib import Path

_LINE = re.compile(r"(Failed|Accepted) \w+ for (?:invalid user )?\S+ from (\S+) port \d+ ssh2 session=(\S+)$")


def solve(files: list[Path], known: dict[str, str]) -> str:
    fails: Counter[str] = Counter()
    accepted: dict[str, list[str]] = {}
    for line in gzip.decompress(Path(files[0]).read_bytes()).decode().splitlines():
        m = _LINE.search(line)
        if not m:
            continue
        kind, ip, session = m.groups()
        if kind == "Failed":
            fails[ip] += 1
        else:
            accepted.setdefault(ip, []).append(session)
    ip = max(accepted, key=lambda i: fails[i])
    return known["_prefix"] + "{" + accepted[ip][0] + "}"
