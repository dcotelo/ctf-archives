"""Deterministic PKWARE ZipCrypto archive writer.

Written by hand because `zip -P` draws each member's 12-byte encryption header
from the OS RNG, so its output can never be byte-identical across builds. Here
those bytes come from `random.Random(f"{seed_tag}|{password}")`: same inputs,
same archive, and two archives sharing a `seed_tag` but not a password still
get independent header bytes.
"""
from __future__ import annotations

import random
import struct
import zlib
from pathlib import Path


def _crc_table() -> list[int]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        table.append(c)
    return table


_T = _crc_table()


class _Keys:
    """Traditional PKWARE (ZipCrypto) stream cipher state."""

    def __init__(self, pw: bytes) -> None:
        self.k = [0x12345678, 0x23456789, 0x34567890]
        for b in pw:
            self.update(b)

    def update(self, b: int) -> None:
        k = self.k
        k[0] = (k[0] >> 8) ^ _T[(k[0] ^ b) & 0xFF]
        k[1] = ((k[1] + (k[0] & 0xFF)) * 134775813 + 1) & 0xFFFFFFFF
        k[2] = (k[2] >> 8) ^ _T[(k[2] ^ (k[1] >> 24)) & 0xFF]

    def encrypt(self, data: bytes) -> bytes:
        out = bytearray()
        for p in data:
            t = (self.k[2] | 2) & 0xFFFF
            out.append(p ^ (((t * (t ^ 1)) >> 8) & 0xFF))
            self.update(p)
        return bytes(out)


def _encrypt(data: bytes, pw: bytes, crc: int, rng: random.Random) -> bytes:
    # 11 random bytes, then the CRC's high byte: the check byte unzip verifies.
    header = bytes(rng.randbytes(11)) + bytes([crc >> 24])
    return _Keys(pw).encrypt(header + data)


def _deflate(data: bytes) -> bytes:
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return c.compress(data) + c.flush()


def _dos(date_time: tuple[int, int, int, int, int, int]) -> tuple[int, int]:
    y, mo, d, h, mi, s = date_time
    return ((y - 1980) << 9) | (mo << 5) | d, (h << 11) | (mi << 5) | (s // 2)


def zipcrypto_bytes(members: list[tuple[str, bytes, bool]], password: str,
                    seed_tag: int | str,
                    date_time: tuple[int, int, int, int, int, int]) -> bytes:
    """members: (name, content, stored); stored=True keeps the bytes as-is,
    False deflates them. Every member gets the same `date_time` (local time,
    2-second resolution) and is encrypted with `password`."""
    rng = random.Random(f"{seed_tag}|{password}")
    pw = password.encode()
    dos_date, dos_time = _dos(date_time)
    body = bytearray()
    central = bytearray()
    for name, content, stored in members:
        crc = zlib.crc32(content)
        payload = content if stored else _deflate(content)
        method = 0 if stored else 8
        enc = _encrypt(payload, pw, crc, rng)
        nm = name.encode()
        offset = len(body)
        body += struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 1, method, dos_time, dos_date,
                            crc, len(enc), len(content), len(nm), 0) + nm + enc
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 1, method, dos_time,
                               dos_date, crc, len(enc), len(content), len(nm), 0, 0, 0, 0,
                               0, offset) + nm
    eocd = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(members), len(members),
                       len(central), len(body), 0)
    return bytes(body) + bytes(central) + eocd


def write_zipcrypto(path: Path, members: list[tuple[str, bytes, bool]], password: str,
                    seed_tag: int | str,
                    date_time: tuple[int, int, int, int, int, int]) -> None:
    """Write `zipcrypto_bytes(...)` to `path`."""
    Path(path).write_bytes(zipcrypto_bytes(members, password, seed_tag, date_time))
