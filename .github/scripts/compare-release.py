#!/usr/bin/env python3
"""Compare built archives with the published ones, and name every challenge that differs.

    compare-release.py <published-dir> <built-dir>
"""
import json
import sys
from pathlib import Path


def items(path):
    out = {}
    for c in json.loads(path.read_text())["classic"]["challenges"]:
        files = c.pop("attachments", None) or []
        out[f"{c['id']}: text, flag or settings"] = c
        for a in files:
            out[f"{c['id']}: {a['name']}"] = a["sha256"]
    return out


def main(published, built):
    bad = 0
    names = sorted(p.name for p in Path(published).glob("*.json"))
    if not names:
        sys.exit(f"no archives in {published}")
    for name in names:
        old, new = Path(published, name), Path(built, name)
        if old.read_bytes() == new.read_bytes():
            print(f"same    {name}")
            continue
        bad = 1
        a, b = items(old), items(new)
        diff = [k for k in sorted({**a, **b}) if a.get(k) != b.get(k)]
        print(f"DIFFERS {name}")
        for k in diff or ["event settings or file order"]:
            print(f"        {k}")
    return bad


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
