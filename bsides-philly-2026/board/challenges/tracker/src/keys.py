"""Key format check for the Schuylkill Pretzel Works delivery tracker.

A live key is `spw_live_` plus 32 lowercase hex digits. The last two digits
are the CRC-8 (poly 0x07) of the first thirty, as two hex digits.
"""
from __future__ import annotations

import re

_SHAPE = re.compile(r"spw_live_([0-9a-f]{30})([0-9a-f]{2})")


def crc8(text: str) -> int:
    crc = 0
    for byte in text.encode():
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def is_valid_key(k: str) -> bool:
    m = _SHAPE.fullmatch(k)
    return bool(m) and int(m.group(2), 16) == crc8(m.group(1))
