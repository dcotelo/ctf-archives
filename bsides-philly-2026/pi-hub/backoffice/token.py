"""ops_session: base64url(json) + "." + 8-hex crc32(json).

Deliberately forgeable (Back Office step 1): crc32 is a checksum, not a
signature, so anyone who recognises it can re-encode a payload with
role "operator". decode() must never raise on hostile input.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
import zlib

MAX_TOKEN = 2048
_B64URL = re.compile(r"^[A-Za-z0-9_-]+$")
_CRC = re.compile(r"^[0-9a-f]{8}$")


def encode(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{body}.{zlib.crc32(raw):08x}"


def decode(token: object) -> dict | None:
    try:
        if not isinstance(token, str) or len(token) > MAX_TOKEN or token.count(".") != 1:
            return None
        body, crc = token.split(".")
        if not _B64URL.fullmatch(body) or not _CRC.fullmatch(crc):
            return None
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if f"{zlib.crc32(raw):08x}" != crc:
            return None
        payload = json.loads(raw)
        return payload if isinstance(payload, dict) else None
    except (ValueError, binascii.Error, RecursionError):
        return None
