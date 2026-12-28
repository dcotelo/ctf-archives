"""The key (chain step 3): an inert "locker" ELF plus the backup it locked.

`pzlock` is a static, libc-free x86-64 Linux binary built from implant.c.tmpl
in a digest-pinned gcc image. Its derive_key() turns three per-event tables
in .data into the 32-byte AES key; the key itself is in no file. `backup.enc`
is pos-backup.sql under AES-256-GCM, laid out nonce(12) | ciphertext | tag(16),
no associated data. Both ship in a ZipCrypto zip whose password is the full
step-2 flag.
"""
from __future__ import annotations

import hashlib
import random
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from string import Template

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from lib.canon import COMPANY, DOMAIN, SEED, STAFF, T0
from lib.config import Flags
from lib.zipcrypto import write_zipcrypto

ARCHIVE = "key.zip"
IMPLANT = "pzlock"
BACKUP = "backup.enc"
SQL_NAME = "pos-backup.sql"
ZIP_TIME = (2026, 12, 11, 0, 15, 0)
DUMP_AT = datetime(2026, 12, 10, 23, 31, 7, tzinfo=T0.tzinfo)
HERE = Path(__file__).parent
DOCKERFILE = HERE / "Dockerfile"
TEMPLATE = HERE / "implant.c.tmpl"
IMAGE = re.search(r"^FROM --platform=linux/amd64 (\S+)$", DOCKERFILE.read_text(), re.M).group(1)


@dataclass(frozen=True)
class Tables:
    t2: list[int]
    perm: list[int]
    t1: list[int]
    s0: int
    mul: int

    def blob(self) -> bytes:
        """The tables as the binary stores them (struct lock_tab, no padding)."""
        return bytes(self.t2 + self.perm + self.t1 + [self.s0, self.mul])


def _rol(v: int, r: int) -> int:
    return ((v << r) | (v >> (8 - r))) & 0xFF


def _ror(v: int, r: int) -> int:
    return ((v >> r) | (v << (8 - r))) & 0xFF


def derive(t: Tables) -> bytes:
    """derive_key() from implant.c.tmpl, line for line."""
    out, s = bytearray(), t.s0
    for i in range(32):
        b = t.t1[t.perm[i]] ^ t.t2[i]
        b = _rol(b, (i * 3) % 7 + 1)
        b = (b + s) & 0xFF
        s = (s * t.mul + b) & 0xFF
        out.append(b ^ ((i * 0x1F + 0x6B) & 0xFF))
    return bytes(out)


def aes_key(flags: Flags, seed: int = SEED) -> bytes:
    """Per event: changes with the flags, so a leaked generator alone does not give it."""
    return hashlib.sha256(f"pzlock|{seed}|{flags.leak}|{flags.key}".encode()).digest()


def decoy(seed: int = SEED) -> str:
    """A key-shaped 64-hex "build" string in the binary; it decrypts nothing."""
    return random.Random(f"key-decoy-{seed}").randbytes(32).hex()


DECOY = decoy(SEED)


def tables(flags: Flags, seed: int = SEED) -> Tables:
    """Random t2/perm/s0/mul from the seed, then t1 solved so derive() == aes_key()."""
    rng = random.Random(f"key-tables-{seed}")
    t2 = list(rng.randbytes(32))
    perm = list(range(32))
    while perm == list(range(32)):
        rng.shuffle(perm)
    s0, mul = rng.randrange(256), rng.randrange(1, 256, 2)
    key = aes_key(flags, seed)
    t1, s = [0] * 32, s0
    for i in range(32):
        b = key[i] ^ ((i * 0x1F + 0x6B) & 0xFF)
        t1[perm[i]] = _ror((b - s) & 0xFF, (i * 3) % 7 + 1) ^ t2[i]
        s = (s * mul + b) & 0xFF
    t = Tables(t2, perm, t1, s0, mul)
    if derive(t) != key:
        raise AssertionError("key: table inversion does not round-trip")
    return t


def _c_array(values: list[int]) -> str:
    return "{" + ", ".join(f"0x{v:02x}" for v in values) + "}"


def source(flags: Flags, seed: int = SEED) -> str:
    t = tables(flags, seed)
    tab = (f"{{\n    {_c_array(t.t2)},\n    {_c_array(t.perm)},\n    {_c_array(t.t1)},\n"
           f"    0x{t.s0:02x}, 0x{t.mul:02x},\n}}")
    return Template(TEMPLATE.read_text()).substitute(TAB=tab, DECOY=decoy(seed))


def _builder() -> str:
    """Build (once, cached by Dockerfile hash) the builder image from the Dockerfile alone."""
    text = DOCKERFILE.read_bytes()
    tag = f"board-key-builder:{hashlib.sha256(text).hexdigest()[:12]}"
    have = subprocess.run(["docker", "image", "inspect", tag], capture_output=True)
    if have.returncode != 0:
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "-q", "-t", tag, "-"],
                       input=text, check=True, capture_output=True)
    return tag


def compile_implant(src: str) -> bytes:
    run = subprocess.run(["docker", "run", "--rm", "-i", "--platform", "linux/amd64",
                          "--network", "none", _builder()],
                         input=src.encode(), capture_output=True, timeout=300)
    if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
        raise RuntimeError(f"key: implant build failed: {run.stderr.decode(errors='replace')}")
    return run.stdout


_ITEMS = [("Classic Soft Pretzel", 3.25), ("Salted Twist", 3.50), ("Cinnamon Sugar Twist", 3.95),
          ("Everything Pretzel", 3.75), ("Pretzel Rod (6)", 5.50), ("Pretzel Bites", 4.75),
          ("Jalapeno Cheddar", 4.25), ("Rye Knot", 3.50), ("Philly Dozen Box", 19.00),
          ("Mustard Cup", 0.75), ("Cheese Dip", 1.25), ("Coffee 12oz", 2.25),
          ("Lemonade", 2.75), ("Water Ice", 3.00), ("Wholesale Case (48)", 62.00)]
_STORES = [(1, "Manayunk", "4301 Main St"), (2, "Fishtown", "1220 Frankford Ave"),
           (3, "Reading Terminal", "51 N 12th St"), (4, "Conshohocken", "17 Fayette St")]
_PAY = ["card", "card", "card", "cash", "cash", "gift", "loyalty"]
_OVERRIDE_NOTES = ["price match, competitor flyer", "void: double scan", "staff meal",
                   "comp: late order", "refund: stale batch", "drawer count correction",
                   "wholesale discount applied", "manager test sale"]


def _q(v: object) -> str:
    if isinstance(v, str):
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return str(v)


def _insert(table: str, rows: list[tuple]) -> str:
    vals = ",\n".join("(" + ",".join(_q(v) for v in r) + ")" for r in rows)
    return (f"LOCK TABLES `{table}` WRITE;\n"
            f"INSERT INTO `{table}` VALUES\n{vals};\nUNLOCK TABLES;\n")


def pos_backup_sql(flags: Flags, seed: int = SEED) -> bytes:
    rng = random.Random(f"key-sql-{seed}")
    out = [
        "-- MariaDB dump 10.19  Distrib 10.11.6-MariaDB, for debian-linux-gnu (x86_64)\n--\n"
        f"-- Host: pos-db01.{DOMAIN}    Database: pos\n"
        "-- ------------------------------------------------------\n"
        f"-- {COMPANY} point of sale, nightly dump\n\n"
        "/*!40101 SET NAMES utf8mb4 */;\n/*!40014 SET FOREIGN_KEY_CHECKS=0 */;\n\n",
        "CREATE TABLE `stores` (\n  `id` int NOT NULL,\n  `name` varchar(64),\n"
        "  `address` varchar(128),\n  PRIMARY KEY (`id`)\n);\n",
        _insert("stores", [(s, n, f"{a}, Philadelphia PA") for s, n, a in _STORES]),
        "\nCREATE TABLE `products` (\n  `sku` int NOT NULL,\n  `name` varchar(64),\n"
        "  `price` decimal(8,2),\n  PRIMARY KEY (`sku`)\n);\n",
        _insert("products", [(1000 + i, n, f"{p:.2f}") for i, (n, p) in enumerate(_ITEMS)]),
    ]
    sales = []
    t = DUMP_AT - timedelta(days=3)
    for i in range(900):
        t += timedelta(seconds=rng.randint(30, 600))
        sku = rng.randrange(len(_ITEMS))
        qty = rng.choice([1, 1, 1, 2, 2, 3, 6])
        sales.append((50001 + i, rng.choice(_STORES)[0], f"{t:%Y-%m-%d %H:%M:%S}", 1000 + sku,
                      qty, f"{_ITEMS[sku][1] * qty:.2f}", rng.choice(_PAY)))
    out += ["\nCREATE TABLE `sales` (\n  `id` int NOT NULL,\n  `store_id` int,\n"
            "  `sold_at` datetime,\n  `sku` int,\n  `qty` int,\n  `total` decimal(10,2),\n"
            "  `tender` varchar(16),\n  PRIMARY KEY (`id`)\n);\n", _insert("sales", sales)]
    managers = [p["user"] for p in STAFF if "Manager" in p["role"] or "Lead" in p["role"]]
    overrides = []
    flag_at = rng.randint(18, 30)
    t = DUMP_AT - timedelta(days=21)
    for i in range(40):
        t += timedelta(hours=rng.randint(4, 20))
        note = (f"safe code rotated after audit, ref {flags.key}" if i == flag_at
                else rng.choice(_OVERRIDE_NOTES))
        overrides.append((701 + i, rng.choice(_STORES)[0], f"{t:%Y-%m-%d %H:%M:%S}",
                          rng.choice(managers), note))
    out += ["\nCREATE TABLE `manager_overrides` (\n  `id` int NOT NULL,\n  `store_id` int,\n"
            "  `at` datetime,\n  `manager` varchar(32),\n  `note` varchar(255),\n"
            "  PRIMARY KEY (`id`)\n);\n", _insert("manager_overrides", overrides),
            f"\n-- Dump completed on {DUMP_AT:%Y-%m-%d %H:%M:%S}\n"]
    return "".join(out).encode()


def encrypt_backup(plain: bytes, key: bytes) -> bytes:
    """nonce(12) | ciphertext | tag(16), no associated data.

    The nonce is derived from the key itself, not the build seed, so a leaked
    generator alone can't predict it ahead of the key the binary builds.
    """
    nonce = hashlib.sha256(b"pzlock-nonce|" + key).digest()[:12]
    return nonce + AESGCM(key).encrypt(nonce, plain, None)


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    elf = compile_implant(source(flags, seed))
    enc = encrypt_backup(pos_backup_sql(flags, seed), aes_key(flags, seed))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / ARCHIVE
    write_zipcrypto(path, [(IMPLANT, elf, False), (BACKUP, enc, True)], flags.leak,
                    f"key-{seed}", ZIP_TIME)
    return [path]
