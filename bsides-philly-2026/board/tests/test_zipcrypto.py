import zipfile

import pytest

from lib.zipcrypto import write_zipcrypto

WHEN = (2026, 12, 10, 21, 30, 0)
MEMBERS = [
    ("notes.txt", b"rye, salt, lye\n" * 50, False),
    ("raw.bin", bytes(range(256)), True),
]


def test_round_trip(tmp_path):
    path = tmp_path / "a.zip"
    write_zipcrypto(path, MEMBERS, "bsides{p_w}", "unit", WHEN)
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        assert [i.filename for i in infos] == ["notes.txt", "raw.bin"]
        assert [i.compress_type for i in infos] == [zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED]
        assert all(i.flag_bits & 1 for i in infos)
        assert all(i.date_time == WHEN for i in infos)
        for (name, data, _), info in zip(MEMBERS, infos):
            assert zf.read(info, pwd=b"bsides{p_w}") == data


def test_wrong_password_fails(tmp_path):
    path = tmp_path / "a.zip"
    write_zipcrypto(path, MEMBERS, "bsides{p_w}", "unit", WHEN)
    with zipfile.ZipFile(path) as zf:
        for pwd in (b"bsides{p_x}", b""):
            with pytest.raises(RuntimeError):
                zf.read("notes.txt", pwd=pwd)


def test_deterministic_and_seeded(tmp_path):
    a, b, c = (tmp_path / n for n in ("a.zip", "b.zip", "c.zip"))
    write_zipcrypto(a, MEMBERS, "pw", "unit", WHEN)
    write_zipcrypto(b, MEMBERS, "pw", "unit", WHEN)
    write_zipcrypto(c, MEMBERS, "pw", "other", WHEN)
    assert a.read_bytes() == b.read_bytes()
    assert a.read_bytes() != c.read_bytes()
