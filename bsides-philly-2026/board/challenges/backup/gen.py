"""Backup zip: a ZipCrypto archive whose stored member is the public company logo."""
from __future__ import annotations

import random
import string
from pathlib import Path

from lib.canon import COMPANY, DOMAIN, LOGO_PNG, SEED, STAFF
from lib.config import Flags
from lib.zipcrypto import zipcrypto_bytes

ARCHIVE = "backup-2026-12-09.zip"
LOGO = "pretzel-logo.png"
ZIP_TIME = (2026, 12, 9, 23, 30, 0)
_ALNUM = string.ascii_letters + string.digits


def password(flags: Flags, seed: int = SEED) -> str:
    """24 seeded random alphanumerics, tied to the flag so a leaked generator
    plus an old build's password can't be replayed against a new event."""
    rng = random.Random(f"backup-password-{seed}|{flags.backup}")
    return "".join(rng.choice(_ALNUM) for _ in range(24))


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    flag = flags.backup

    roster = "".join(f"{p['user']}@{DOMAIN}\t{p['name']}\t{p['role']}\n" for p in STAFF)
    notes = (f"{COMPANY} nightly backup, 2026-12-09 23:30 ET\n"
             "Source: \\\\bakery-fs01\\shared\n"
             "Retention: 14 days, offsite copy via the rotating USB drive.\n"
             "Restore contact: IT Administrator.\n").encode()
    members = [
        ("README-backup.txt", notes, False),
        (LOGO, LOGO_PNG, True),
        ("staff-directory.tsv", roster.encode(), False),
        ("flag.txt", (flag + "\n").encode(), False),
    ]
    data = zipcrypto_bytes(members, password(flags, seed), seed, ZIP_TIME)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    zpath, lpath = out / ARCHIVE, out / LOGO
    zpath.write_bytes(data)
    lpath.write_bytes(LOGO_PNG)
    return [zpath, lpath]
