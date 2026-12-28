"""Shared assertions and helpers for challenge tests."""
from __future__ import annotations

import gzip
import importlib
import io
import re
import zipfile
import zlib
from pathlib import Path

from lib.config import Flags

MAX_FILE = 5 * 1024 * 1024

# Earlier chain flags a player would hold when attempting each step; `_prefix` is always present.
_CHAIN = ("patient_zero", "leak", "key")


def _known_for(slug: str, flags: Flags) -> dict[str, str]:
    known = {"_prefix": flags.prefix}
    if slug in _CHAIN:
        known.update({s: getattr(flags, s) for s in _CHAIN[:_CHAIN.index(slug)]})
    return known


def build_and_solve(slug: str, tmp_path: Path, flags: Flags) -> tuple[list[Path], str]:
    gen = importlib.import_module(f"challenges.{slug}.gen")
    solve = importlib.import_module(f"challenges.{slug}.solve")
    files = gen.build(flags, Path(tmp_path) / "out")
    return files, solve.solve(files, _known_for(slug, flags))


def assert_size_ok(files: list[Path]) -> None:
    for f in files:
        size = Path(f).stat().st_size
        assert size <= MAX_FILE, f"{f} is {size} bytes, over the 5 MB cap"


def _contains(data: bytes, needle: bytes, depth: int = 0) -> bool:
    """True if needle is in data or in any gzip stream / zip member found at any offset.

    Encrypted zip members are opaque and skipped; a corrupt member never stops the
    scan of later ones.
    """
    if needle in data:
        return True
    if depth > 4:
        return False
    for m in re.finditer(b"\x1f\x8b\x08", data):
        try:
            inner = zlib.decompressobj(31).decompress(data[m.start():])
        except zlib.error:
            continue
        if _contains(inner, needle, depth + 1):
            return True
    seen: set[tuple[str, int]] = set()
    starts = [0] + [m.start() for m in re.finditer(b"PK\x03\x04", data)]
    for off in starts:
        try:
            zf = zipfile.ZipFile(io.BytesIO(data[off:]))
        except (zipfile.BadZipFile, ValueError):
            continue
        with zf:
            for info in zf.infolist():
                try:
                    member = zf.read(info)
                except Exception:  # encrypted or corrupt member: opaque, keep scanning
                    continue
                key = (info.filename, zlib.crc32(member))
                if key in seen:
                    continue
                seen.add(key)
                if _contains(member, needle, depth + 1):
                    return True
    return False


def assert_not_plain(files: list[Path], body: str) -> None:
    needle = body.encode()
    for f in files:
        assert not _contains(Path(f).read_bytes(), needle), f"flag body is plain in {f}"


def assert_deterministic(slug: str, tmp_path: Path, flags: Flags) -> None:
    gen = importlib.import_module(f"challenges.{slug}.gen")
    first = gen.build(flags, Path(tmp_path) / "a")
    second = gen.build(flags, Path(tmp_path) / "b")
    assert [p.name for p in first] == [p.name for p in second]
    for a, b in zip(first, second):
        assert a.read_bytes() == b.read_bytes(), f"{a.name} differs between builds"
