import re

from lib import canon


def test_staff_shape():
    assert len(canon.STAFF) >= 25
    assert all({"user", "name", "role"} <= set(s) for s in canon.STAFF)
    assert len({s["user"] for s in canon.STAFF}) == len(canon.STAFF)
    assert canon.VICTIM_USER in {s["user"] for s in canon.STAFF}


def test_synthetic_names_and_ips():
    assert canon.DOMAIN.endswith(".example")
    assert canon.EXFIL_DOMAIN.endswith(".example")
    assert canon.ATTACKER_IP.startswith("203.0.113.")


def test_logo_is_valid_stable_png():
    png = canon.LOGO_PNG
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) >= 2048
    assert re.fullmatch(rb".*IEND.{4}", png, re.S)
    assert canon._make_logo() == png
