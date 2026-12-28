"""Player path: render the ESC/POS stream to text (drop commands), find the odd receipt."""
from __future__ import annotations

import re
from pathlib import Path

# bytes of arguments following each ESC / GS command byte
_ESC_ARGS = {ord("@"): 0, ord("E"): 1, ord("-"): 1, ord("a"): 1, ord("M"): 1, ord("t"): 1,
             ord("d"): 1, ord("!"): 1, ord("3"): 1, ord("2"): 0}
_GS_ARGS = {ord("!"): 1, ord("B"): 1, ord("H"): 1, ord("h"): 1, ord("w"): 1}


def render_all(data: bytes) -> list[str]:
    """Minimal ESC/POS renderer: printable text per receipt, split at each paper cut."""
    receipts: list[str] = []
    cur: list[str] = []
    i, n = 0, len(data)
    while i < n:
        b = data[i]
        if b == 0x1B:
            i += 2 + _ESC_ARGS.get(data[i + 1], 1)
        elif b == 0x1D:
            cmd = data[i + 1]
            if cmd == ord("V"):
                i += 4 if data[i + 2] >= 0x41 else 3  # GS V m, or GS V m n for the feed-and-cut forms
                receipts.append("".join(cur))
                cur = []
            elif cmd == ord("v"):  # raster image: GS v 0 m xL xH yL yH data
                xl, xh, yl, yh = data[i + 4:i + 8]
                i += 8 + (xl + xh * 256) * (yl + yh * 256)
            else:
                i += 2 + _GS_ARGS.get(cmd, 1)
        elif b == 0x0A:
            cur.append("\n")
            i += 1
        else:
            cur.append(chr(b))
            i += 1
    if cur:
        receipts.append("".join(cur))
    return receipts


def solve(files: list[Path], known: dict[str, str]) -> str:
    pattern = re.compile(re.escape(known["_prefix"]) + r"\{[a-z0-9_]+\}")
    hits = []
    for text in render_all(Path(files[0]).read_bytes()):
        m = pattern.search(text.replace("\n", ""))
        if m:
            hits.append(m.group(0))
    assert len(hits) == 1, hits
    return hits[0]
