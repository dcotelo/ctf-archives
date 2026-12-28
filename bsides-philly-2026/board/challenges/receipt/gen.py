"""Receipt printer: a raw ESC/POS dump of a night of order receipts, one of them the ransom note."""
from __future__ import annotations

import random
from pathlib import Path

from lib.canon import COMPANY, SEED, STAFF
from lib.config import Flags

RECEIPTS = 420
WIDTH = 42
ESC, GS, LF = b"\x1b", b"\x1d", b"\n"
_ITEMS = [("Soft pretzel", 3.25), ("Pretzel bites (12)", 6.50), ("Cheese dip", 1.25),
          ("Pretzel dog", 4.75), ("Everything pretzel", 3.75), ("Cinnamon sugar pretzel", 3.95),
          ("Mustard cup", 0.50), ("Rye loaf", 5.50), ("Birch beer", 2.25),
          ("Dozen pretzels", 28.00), ("Pretzel rolls (6)", 7.25), ("Salt bag", 1.00)]
_NOTES = ["extra salt please", "no salt on half", "birthday order, add a candle", "call when ready",
          "pay me in pretzels", "leave at the back door", "extra mustard, extra extra",
          "this is not a ransom, just a big order", "make them crunchy", "for the 6am shift"]
_WORDS = ["salt", "rye", "knot", "dough", "malt", "lye", "bake", "twist", "crust", "oven",
          "mustard", "rack", "proof", "flour", "steam"]


def _styled(text: str, rng: random.Random) -> bytes:
    """Every character preceded by its own bold/underline/font commands."""
    out = bytearray()
    for ch in text:
        out += ESC + b"E" + bytes([rng.randint(0, 1)])
        out += ESC + b"-" + bytes([rng.randint(0, 2)])
        out += ESC + b"M" + bytes([rng.randint(0, 1)])
        out += ch.encode()
    out += ESC + b"E\x00" + ESC + b"-\x00" + ESC + b"M\x00"
    return bytes(out)


def _line(text: str = "") -> bytes:
    return text.encode() + LF


def _wrap(text: str) -> list[str]:
    return [text[i:i + WIDTH] for i in range(0, len(text), WIDTH)] or [""]


def _header(rng: random.Random, n: int, minute: int) -> bytes:
    h, m = divmod(17 * 60 + minute, 60)
    day = "Thu 12/10" if h < 24 else "Fri 12/11"
    h %= 24
    out = bytearray(ESC + b"@" + ESC + b"t\x00")
    # raster logo: GS v 0 m xL xH yL yH data
    out += ESC + b"a\x01" + GS + b"v0\x00" + bytes([6, 0, 24, 0]) + bytes(rng.randrange(256) for _ in range(6 * 24))
    out += ESC + b"E\x01" + _line(COMPANY) + ESC + b"E\x00"
    out += _line("Counter 2 - 14 Wharf St") + ESC + b"a\x00"
    out += _line(f"Order #{1000 + n}   {day} {h:02d}:{m:02d}")
    out += _line("Cashier: " + rng.choice(STAFF)["name"])
    out += _line("-" * WIDTH)
    return bytes(out)


def _receipt(rng: random.Random, n: int, minute: int, tag: str) -> bytes:
    out = bytearray(_header(rng, n, minute))
    total = 0.0
    for name, price in rng.sample(_ITEMS, rng.randint(1, 5)):
        qty = rng.randint(1, 4)
        total += qty * price
        out += _line(f"{qty} x {name}".ljust(WIDTH - 8) + f"{qty * price:8.2f}")
    out += _line("-" * WIDTH)
    out += ESC + b"E\x01" + _line("TOTAL".ljust(WIDTH - 8) + f"{total:8.2f}") + ESC + b"E\x00"
    if rng.random() < 0.3:
        out += _line("Note: " + rng.choice(_NOTES))
    out += ESC + b"a\x01" + _line("PICKUP TAG") + _styled(tag, rng) + LF
    out += _line("Thank you! Salt is forever.") + ESC + b"a\x00"
    out += ESC + b"d\x04" + GS + b"V\x42\x00"
    return bytes(out)


def _ransom(rng: random.Random, n: int, minute: int, flag: str) -> bytes:
    out = bytearray(_header(rng, n, minute))
    out += ESC + b"a\x01" + GS + b"!\x11" + ESC + b"E\x01"
    out += _line("YOUR RECIPES ARE OURS") + GS + b"!\x00" + ESC + b"E\x00" + LF
    for text in ("We have your files and your",
                 "customer list. Pay or the starter",
                 "culture goes public.",
                 "",
                 "Proof of access:"):
        out += _line(text)
    for piece in _wrap(flag):
        out += _styled(piece, rng) + LF
    out += LF + _line("Wait for our message.") + ESC + b"a\x00"
    out += ESC + b"d\x04" + GS + b"V\x42\x00"
    return bytes(out)


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    rng = random.Random(seed)
    flag = flags.receipt
    ransom_at = rng.randint(RECEIPTS // 3, 2 * RECEIPTS // 3)
    data = bytearray()
    minute = 0
    for n in range(RECEIPTS):
        minute += rng.randint(1, 3)
        if n == ransom_at:
            data += _ransom(rng, n, minute, flag)
        else:
            tag = "_".join(rng.sample(_WORDS, 2)) + f"_{rng.randint(1000, 9999)}"
            data += _receipt(rng, n, minute, tag)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "print.bin"
    path.write_bytes(bytes(data))
    return [path]
