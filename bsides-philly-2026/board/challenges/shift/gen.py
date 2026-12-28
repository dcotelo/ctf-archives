"""Shift schedule: the week's rota, with a veryHidden sheet that holds the flag."""
from __future__ import annotations

import io
import random
import re
import zipfile
from datetime import datetime
from pathlib import Path

import openpyxl

from lib.canon import COMPANY, SEED, STAFF, VICTIM_USER
from lib.config import Flags

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_SHIFTS = (("04:00", "12:00"), ("06:00", "14:00"), ("08:00", "16:00"),
           ("10:00", "18:00"), ("12:00", "20:00"), ("14:00", "22:00"))
VICTIM_THU = ("08:00", "17:00")  # spans T0 (16:42)
_FIXED = datetime(2026, 12, 7, 9, 0, 0)
_ZIP_DATE = (2026, 12, 7, 9, 0, 0)
# openpyxl stamps the save time as "modified"; pinned so every build is identical.
_MODIFIED = b"2026-12-02T14:25:59Z"


def _stable_zip(raw: bytes) -> bytes:
    """Rewrite the archive with sorted entries and a fixed date_time."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, \
            zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as dst:
        for name in sorted(src.namelist()):
            info = zipfile.ZipInfo(name, _ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            data = src.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + _MODIFIED, data)
            dst.writestr(info, data)
    return out.getvalue()


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    rng = random.Random(seed)
    wb = openpyxl.Workbook()
    week = wb.active
    week.title = "Week"
    week.append(["Day", "Name", "Role", "Start", "End"])
    for day in DAYS:
        for p in STAFF:
            if day == "Thu" and p["user"] == VICTIM_USER:
                start, end = VICTIM_THU
            elif rng.random() < (0.55 if day in ("Sat", "Sun") else 0.85):
                start, end = rng.choice(_SHIFTS)
            else:
                continue
            week.append([day, p["name"], p["role"], start, end])
    week.freeze_panes = "A2"
    for col, width in zip("ABCDE", (6, 22, 26, 8, 8)):
        week.column_dimensions[col].width = width

    cover = wb.create_sheet("Cover")
    cover["A1"] = f"{COMPANY}: staff rota, week of 7 Dec 2026"
    cover["A2"] = "Maintained by HR. Swap requests go through the shift lead."
    cover["A3"] = "Break times are on the wall chart, not in this file."

    notes = wb.create_sheet("notes")
    notes["A1"] = "internal: do not distribute"
    notes["A2"] = "audit token"
    notes["B2"] = flags.shift
    notes.sheet_state = "veryHidden"

    wb.properties.creator = "HR"
    wb.properties.lastModifiedBy = "HR"
    wb.properties.created = _FIXED

    buf = io.BytesIO()
    wb.save(buf)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "schedule.xlsx"
    path.write_bytes(_stable_zip(buf.getvalue()))
    return [path]
