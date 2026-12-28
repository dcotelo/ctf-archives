import gzip
import zipfile

import pytest

from lib.testing import assert_not_plain, assert_size_ok


def test_not_plain_detects_zip_and_gzip(tmp_path):
    z = tmp_path / "a.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("n.txt", "xx dummy_body xx")
    g = tmp_path / "b.gz"
    g.write_bytes(gzip.compress(b"dummy_body"))
    for f in (z, g):
        with pytest.raises(AssertionError):
            assert_not_plain([f], "dummy_body")
    clean = tmp_path / "c.txt"
    clean.write_bytes(b"nothing here")
    assert_not_plain([clean], "dummy_body")


def test_size_cap(tmp_path):
    big = tmp_path / "big.bin"
    big.write_bytes(b"\0" * (5 * 1024 * 1024 + 1))
    with pytest.raises(AssertionError):
        assert_size_ok([big])


# --- assert_not_plain hardening ---
import subprocess
import sys
import types
import zipfile as _zf
import gzip as _gz
from pathlib import Path

from lib.config import load_flags
from lib.testing import assert_deterministic, build_and_solve

BODY = "dummy_body"


def _zip_bytes(members):
    buf = __import__("io").BytesIO()
    with _zf.ZipFile(buf, "w", _zf.ZIP_DEFLATED) as zf:
        for name, data in members:
            zf.writestr(name, data)
    return buf.getvalue()


def _fails(tmp_path, data):
    f = tmp_path / "t.bin"
    f.write_bytes(data)
    with pytest.raises(AssertionError):
        assert_not_plain([f], BODY)


def test_zip_in_gzip(tmp_path):
    _fails(tmp_path, _gz.compress(_zip_bytes([("a", b"x" * 50 + BODY.encode())])))


def test_gzip_in_zip(tmp_path):
    _fails(tmp_path, _zip_bytes([("a.gz", _gz.compress(BODY.encode()))]))


def test_later_member_after_corrupt_member(tmp_path):
    data = bytearray(_zip_bytes([("a", __import__("os").urandom(400)), ("b", BODY.encode() * 3 + b"z" * 100)]))
    # corrupt the first member's stored data so its CRC/inflate fails
    i = data.index(b"PK\x03\x04") + 60
    data[i:i + 4] = b"\xff" * 4
    _fails(tmp_path, bytes(data))


def test_multi_member_later_member(tmp_path):
    _fails(tmp_path, _zip_bytes([("a", b"nothing"), ("b", b"nothing"), ("c", BODY.encode())]))


def test_embedded_zip_after_leading_bytes(tmp_path):
    _fails(tmp_path, b"JUNKHEADER" * 5 + _zip_bytes([("a", BODY.encode())]))


def test_encrypted_member_is_opaque(tmp_path):
    plain = tmp_path / "secret.txt"
    plain.write_text(BODY)
    z = tmp_path / "enc.zip"
    subprocess.run(["zip", "-q", "-j", "-P", "pw", str(z), str(plain)], check=True)
    plain.unlink()
    assert_not_plain([z], BODY)


# --- build_and_solve / assert_deterministic ---
FLAGS = load_flags(Path(__file__).parent.parent / "event.env.example")


def _stub(monkeypatch, slug, build, solve):
    for name in ("challenges", f"challenges.{slug}"):
        if name not in sys.modules:
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    gen = types.ModuleType(f"challenges.{slug}.gen")
    gen.build = build
    sol = types.ModuleType(f"challenges.{slug}.solve")
    sol.solve = solve
    monkeypatch.setitem(sys.modules, f"challenges.{slug}.gen", gen)
    monkeypatch.setitem(sys.modules, f"challenges.{slug}.solve", sol)


def _writer(content):
    def build(flags, out, seed=0):
        out.mkdir(parents=True, exist_ok=True)
        f = out / "a.txt"
        f.write_bytes(content())
        return [f]
    return build


@pytest.mark.parametrize("slug,expected", [
    ("patient_zero", {"_prefix": FLAGS.prefix}),
    ("leak", {"_prefix": FLAGS.prefix, "patient_zero": FLAGS.patient_zero}),
    ("key", {"_prefix": FLAGS.prefix, "patient_zero": FLAGS.patient_zero, "leak": FLAGS.leak}),
    ("front_door", {"_prefix": FLAGS.prefix}),
])
def test_build_and_solve_known(monkeypatch, tmp_path, slug, expected):
    seen = {}

    def solve(files, known):
        seen.update(known)
        return "answer-" + slug

    _stub(monkeypatch, slug, _writer(lambda: b"x"), solve)
    files, answer = build_and_solve(slug, tmp_path, FLAGS)
    assert [f.name for f in files] == ["a.txt"] and files[0].exists()
    assert answer == "answer-" + slug
    assert seen == expected


def test_deterministic_passes_on_stable_build(monkeypatch, tmp_path):
    _stub(monkeypatch, "leak", _writer(lambda: b"same"), lambda f, k: "")
    assert_deterministic("leak", tmp_path, FLAGS)


def test_deterministic_fails_on_unstable_build(monkeypatch, tmp_path):
    counter = iter(range(100))
    _stub(monkeypatch, "leak", _writer(lambda: str(next(counter)).encode()), lambda f, k: "")
    with pytest.raises(AssertionError, match="differs"):
        assert_deterministic("leak", tmp_path, FLAGS)
