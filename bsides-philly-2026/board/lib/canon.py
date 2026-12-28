"""Incident canon shared by every challenge. All names, domains and IPs are synthetic."""
from __future__ import annotations

import struct
import zlib
from datetime import datetime
from zoneinfo import ZoneInfo

COMPANY = "Schuylkill Pretzel Works"
DOMAIN = "pretzelworks.example"
ATTACKER_IP = "203.0.113.66"
EXFIL_DOMAIN = "cdn-sync.badpretzel.example"
SEED = 20261211
T0 = datetime(2026, 12, 10, 16, 42, tzinfo=ZoneInfo("America/New_York"))

_PEOPLE = [
    ("mkowalski", "Marta Kowalski", "Head Baker"),
    ("dbrennan", "Declan Brennan", "Operations Manager"),
    ("tnguyen", "Thao Nguyen", "Accounts Payable Clerk"),
    ("rosei", "Rosa Iannelli", "Retail Manager"),
    ("jwhitfield", "Jerome Whitfield", "Delivery Dispatcher"),
    ("ppatel", "Priya Patel", "IT Administrator"),
    ("lschmidt", "Lukas Schmidt", "Production Supervisor"),
    ("cobrien", "Colleen O'Brien", "HR Coordinator"),
    ("afranklin", "Andre Franklin", "Driver"),
    ("sromano", "Sofia Romano", "Shift Lead"),
    ("hmueller", "Hans Mueller", "Quality Inspector"),
    ("kdawson", "Keisha Dawson", "Loyalty Program Manager"),
    ("bfitzgerald", "Brian Fitzgerald", "Finance Director"),
    ("ytanaka", "Yuki Tanaka", "Packaging Lead"),
    ("mgreene", "Marcus Greene", "Warehouse Associate"),
    ("elopez", "Elena Lopez", "Customer Support"),
    ("owalsh", "Oliver Walsh", "Maintenance Technician"),
    ("npetrov", "Nadia Petrov", "Marketing Specialist"),
    ("tabbott", "Tyrone Abbott", "Driver"),
    ("ischwartz", "Irene Schwartz", "Bakery Associate"),
    ("vramirez", "Victor Ramirez", "Night Baker"),
    ("cmurphy", "Claire Murphy", "Purchasing Agent"),
    ("dkhan", "Danish Khan", "Systems Engineer"),
    ("fbianchi", "Francesca Bianchi", "Store Clerk"),
    ("gjackson", "Gloria Jackson", "Payroll Specialist"),
    ("hlindqvist", "Henrik Lindqvist", "Logistics Planner"),
]

STAFF: list[dict] = [{"user": u, "name": n, "role": r} for u, n, r in _PEOPLE]
VICTIM_USER = "tnguyen"


def _make_logo() -> bytes:
    """Deterministic 96x96 RGB PNG: a pretzel-ish knot on a dithered cream field."""
    size = 96
    rng = 12345
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
            noise = (rng >> 16) % 14
            cx, cy = x - 48, y - 48
            d_left = ((cx + 14) ** 2 + (cy + 4) ** 2) ** 0.5
            d_right = ((cx - 14) ** 2 + (cy + 4) ** 2) ** 0.5
            on_loop = abs(d_left - 17) < 4 or abs(d_right - 17) < 4
            on_legs = abs(abs(cx) - (cy - 8) * 0.6) < 4 and 8 <= cy <= 34
            if on_loop or on_legs:
                row += bytes((150 + noise, 90 + noise, 40 + noise))
            else:
                row += bytes((245 - noise, 232 - noise, 205 - noise))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


LOGO_PNG: bytes = _make_logo()
