"""Player path, scripted: in classes.dex find the routes (jadx shows AdminGate
passing ADMIN_PATH to native adminToken()); in libloyalty.so's .data find the
derive_token() table (t2[n] | perm[n] | t1[n] | s0 | mul, with perm a shuffle
of 0..n-1 as the landmark); rerun the routine keyed by the route."""
from __future__ import annotations

import re
import struct
import zipfile
from pathlib import Path


def _ror(v: int, r: int) -> int:
    return ((v >> r) | (v << (8 - r))) & 0xFF


def _derive(t2: bytes, perm: bytes, t1: bytes, s0: int, mul: int, route: bytes) -> bytes:
    s = s0
    for c in route:
        s = (s * mul + c) & 0xFF
    out = bytearray()
    for i in range(len(perm)):
        x = _ror(t1[perm[i]] ^ t2[i], (i * 5) % 7 + 1) ^ s
        s = (s * mul + route[i % len(route)]) & 0xFF
        out.append((x + i * 0x2D + 0x51) & 0xFF)
    return bytes(out)


def _data_section(elf: bytes) -> bytes:
    shoff, = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", elf, 0x3A)
    heads = [struct.unpack_from("<IIQQQQIIQQ", elf, shoff + i * shentsize) for i in range(shnum)]
    names = elf[heads[shstrndx][4]:heads[shstrndx][4] + heads[shstrndx][5]]
    for h in heads:
        if names[h[0]:names.index(b"\0", h[0])] == b".data":
            return elf[h[4]:h[4] + h[5]]
    raise ValueError("no .data section")


def _tables(data: bytes):
    for n in range(8, (len(data) - 2) // 3 + 1):
        want = set(range(n))
        for off in range(0, len(data) - 3 * n - 2 + 1):
            perm = data[off + n:off + 2 * n]
            if set(perm) == want:
                yield (data[off:off + n], perm, data[off + 2 * n:off + 3 * n],
                       data[off + 3 * n], data[off + 3 * n + 1])


def solve(files: list[Path], known: dict[str, str]) -> str:
    flag = re.compile(re.escape(known["_prefix"]).encode() + rb"\{[a-z0-9_]+\}")
    with zipfile.ZipFile(next(Path(f) for f in files if f.suffix == ".apk")) as zf:
        dex = b"".join(zf.read(n) for n in zf.namelist() if re.fullmatch(r"classes\d*\.dex", n))
        lib = zf.read("lib/x86_64/libloyalty.so")
    routes = sorted(set(re.findall(rb"/api/[A-Za-z0-9_./-]+", dex)))
    for table in _tables(_data_section(lib)):
        for route in routes:
            out = _derive(*table, route)
            if flag.fullmatch(out):
                return out.decode()
    raise ValueError("no route opened the native table")
