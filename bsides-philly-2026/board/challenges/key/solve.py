"""Player path, scripted: unzip with the step-2 flag, find derive_key()'s tables
in the binary (the 32-byte permutation of 0..31 is the landmark: t2 sits right
before it, then t1, s0 and mul after it), rerun the routine, and open
backup.enc (nonce 12 | ciphertext | tag 16) with AES-256-GCM."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _rol(v: int, r: int) -> int:
    return ((v << r) | (v >> (8 - r))) & 0xFF


def _derive(t2: bytes, perm: bytes, t1: bytes, s: int, mul: int) -> bytes:
    out = bytearray()
    for i in range(32):
        b = _rol(t1[perm[i]] ^ t2[i], (i * 3) % 7 + 1)
        b = (b + s) & 0xFF
        s = (s * mul + b) & 0xFF
        out.append(b ^ ((i * 0x1F + 0x6B) & 0xFF))
    return bytes(out)


def _candidates(elf: bytes):
    want = set(range(32))
    for off in range(32, len(elf) - 32 - 34):
        perm = elf[off:off + 32]
        if set(perm) == want:
            yield _derive(elf[off - 32:off], perm, elf[off + 32:off + 64],
                          elf[off + 64], elf[off + 65])


def solve(files: list[Path], known: dict[str, str]) -> str:
    prefix = known["_prefix"]
    with zipfile.ZipFile(next(Path(f) for f in files if f.suffix == ".zip")) as zf:
        pwd = known["leak"].encode()
        elf, enc = zf.read("pzlock", pwd=pwd), zf.read("backup.enc", pwd=pwd)
    nonce, body = enc[:12], enc[12:]
    flag = re.compile(re.escape(prefix) + r"\{[a-z0-9_]+\}")
    for key in _candidates(elf):
        try:
            plain = AESGCM(key).decrypt(nonce, body, None).decode()
        except InvalidTag:
            continue
        m = flag.search(plain)
        if m:
            return m.group(0)
    raise ValueError("no table set in the binary opened backup.enc")
