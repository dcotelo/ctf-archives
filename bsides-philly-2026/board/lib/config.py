"""Flag configuration loader."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from lib.canon import VICTIM_USER

SLUGS = (
    "patient_zero", "leak", "key", "front_door", "loyalty",
    "receipt", "tracker", "shift", "backup",
)

_BODY = re.compile(r"[a-z0-9_]+")
_FRONT_DOOR_BODY = re.compile(r"[0-9a-f]{24}")
_TRACKER_BODY = re.compile(r"[a-z0-9_]{16}")
_TOKEN = re.compile(r"[a-z0-9]+")
_PREFIX = re.compile(r"[A-Za-z0-9_]+")
RECEIPT_MAX_FLAG = 42


@dataclass(frozen=True)
class Flags:
    """prefix plus the full flag (`prefix{body}`) for each slug."""

    prefix: str
    patient_zero: str
    leak: str
    key: str
    front_door: str
    loyalty: str
    receipt: str
    tracker: str
    shift: str
    backup: str

    def body(self, slug: str) -> str:
        if slug not in SLUGS:
            raise KeyError(slug)
        full = getattr(self, slug)
        return full[len(self.prefix) + 1:-1]


def _parse(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep:
            raise ValueError(f"{path}: malformed line: {line!r}")
        values[key.strip()] = value.strip()
    return values


def load_flags(path: str | Path) -> Flags:
    values = _parse(Path(path))
    if "FLAG_PREFIX" not in values:
        raise ValueError("FLAG_PREFIX: missing")
    prefix = values["FLAG_PREFIX"]
    if not _PREFIX.fullmatch(prefix):
        raise ValueError(f"FLAG_PREFIX: malformed value {prefix!r}")
    flags: dict[str, str] = {}
    for slug in SLUGS:
        key = f"FLAG_{slug.upper()}"
        if key not in values:
            raise ValueError(f"{key}: missing")
        value = values[key]
        head = prefix + "{"
        if not (value.startswith(head) and value.endswith("}")):
            raise ValueError(f"{key}: must have the shape {prefix}{{body}}")
        if not _BODY.fullmatch(value[len(head):-1]):
            raise ValueError(f"{key}: body must match [a-z0-9_]+")
        if slug == "front_door" and not _FRONT_DOOR_BODY.fullmatch(value[len(head):-1]):
            raise ValueError(f"{key}: body must be exactly 24 lowercase hex chars")
        if slug == "tracker" and not _TRACKER_BODY.fullmatch(value[len(head):-1]):
            raise ValueError(f"{key}: body must be exactly 16 characters from [a-z0-9_]")
        if slug == "receipt" and len(value) > RECEIPT_MAX_FLAG:
            raise ValueError(f"{key}: full flag must be at most {RECEIPT_MAX_FLAG} characters")
        if slug == "patient_zero":
            tokens = value[len(head):-1].split("_")
            if len(tokens) != 3 or not all(_TOKEN.fullmatch(t) for t in tokens):
                raise ValueError(
                    f"{key}: body must be <victim>_<payloadlabel>_<relayhost>, three [a-z0-9]+ tokens")
            if tokens[0] != VICTIM_USER:
                raise ValueError(f"{key}: victim token must be {VICTIM_USER!r}")
        flags[slug] = value
    return Flags(prefix=prefix, **flags)
