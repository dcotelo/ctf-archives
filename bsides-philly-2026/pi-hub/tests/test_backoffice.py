import json

import pytest

from backoffice.maint import create_maint
from backoffice.token import decode, encode
from backoffice.web import create_web


@pytest.fixture
def web(cfg):
    return create_web(cfg).test_client()


@pytest.fixture
def maint(cfg):
    return create_maint(cfg).test_client()


def test_full_chain(web, maint, cfg):
    r = web.post("/login", data={"user": cfg.captive_user, "pin": cfg.captive_pin})
    tok = r.headers["Set-Cookie"].split("ops_session=")[1].split(";")[0]
    assert decode(tok) == {"user": "guest", "role": "guest"}
    assert web.get("/operator").status_code == 403
    web.set_cookie("ops_session", encode({"user": "guest", "role": "operator"}))
    page = web.get("/operator").get_data(as_text=True)
    assert cfg.maint_key in page and ":8081" in page
    h = {"X-Maint-Key": cfg.maint_key}
    assert all(t["owner"] == "guest" for t in maint.get("/v1/tickets", headers=h).json)
    assert cfg.flag_backoffice in maint.get("/v1/tickets/1000", headers=h).get_data(as_text=True)


def test_flag_not_reachable_without_each_step(web, maint, cfg):
    assert maint.get("/v1/tickets/1000").status_code == 401
    assert cfg.maint_key not in web.get("/").get_data(as_text=True)


def test_bad_checksum_rejected(web):
    tok = encode({"user": "guest", "role": "operator"})
    web.set_cookie("ops_session", tok[:-1] + ("0" if tok[-1] != "0" else "1"))
    assert web.get("/operator").status_code == 403


def test_garbage_cookie_is_403(web):
    for junk in ["", ".", "%%%", "a" * 3000, "eyJ9.zz"]:
        web.set_cookie("ops_session", junk)
        assert web.get("/operator").status_code == 403


def test_non_int_ticket_is_404(maint, cfg):
    h = {"X-Maint-Key": cfg.maint_key}
    for bad in ["abc", "-1", "99999999999999999999", "1000;ls"]:
        assert maint.get(f"/v1/tickets/{bad}", headers=h).status_code == 404


# --- beyond the plan's minimum ---

def test_token_shape_is_b64_json_dot_crc32():
    tok = encode({"user": "guest", "role": "guest"})
    body, crc = tok.split(".")
    assert len(crc) == 8 and int(crc, 16) >= 0 and "=" not in body


@pytest.mark.parametrize("junk", [
    None, 123, "", ".", "..", "a.b.c", "%%%", "a" * 5000, "eyJ9.zz",
    encode({"user": "guest", "role": "operator"}) + "x",
])
def test_decode_never_raises(junk):
    assert decode(junk) is None


def test_decode_rejects_non_object_json():
    import base64
    import zlib
    raw = b"[1,2]"
    tok = base64.urlsafe_b64encode(raw).decode().rstrip("=") + "." + format(zlib.crc32(raw), "08x")
    assert decode(tok) is None


def test_wrong_login_no_cookie(web, cfg):
    r = web.post("/login", data={"user": cfg.captive_user, "pin": "nope"})
    assert "ops_session" not in r.headers.get("Set-Cookie", "")


def test_other_roles_are_403(web):
    for role in ["admin", "Operator", "operator ", ["operator"], None]:
        web.set_cookie("ops_session", encode({"user": "guest", "role": role}))
        assert web.get("/operator").status_code == 403


def test_home_needs_session_and_hides_key(web, cfg):
    assert web.get("/home").status_code in (302, 403)
    web.post("/login", data={"user": cfg.captive_user, "pin": cfg.captive_pin})
    body = web.get("/home").get_data(as_text=True)
    assert "guest" in body and cfg.maint_key not in body and cfg.flag_backoffice not in body


def test_wrong_key_is_401(maint):
    for h in [{}, {"X-Maint-Key": ""}, {"X-Maint-Key": "wrong"}]:
        assert maint.get("/v1/tickets", headers=h).status_code == 401


def test_list_hides_flag_and_other_owners(maint, cfg):
    h = {"X-Maint-Key": cfg.maint_key}
    r = maint.get("/v1/tickets", headers=h)
    ids = sorted(t["id"] for t in r.json)
    assert ids == [1037, 1038, 1039, 1040, 1041]
    assert cfg.flag_backoffice not in r.get_data(as_text=True)


def test_idor_range(maint, cfg):
    h = {"X-Maint-Key": cfg.maint_key}
    t = maint.get("/v1/tickets/1000", headers=h).json
    assert t["owner"] == "hub-admin"
    assert maint.get("/v1/tickets/1020", headers=h).status_code == 200
    assert maint.get("/v1/tickets/999", headers=h).status_code == 404
    assert maint.get("/v1/tickets/1042", headers=h).status_code == 404
    flag_hits = [i for i in range(1000, 1042)
                 if cfg.flag_backoffice in maint.get(f"/v1/tickets/{i}", headers=h).get_data(as_text=True)]
    assert flag_hits == [1000]


def test_maint_errors_are_json_not_500(maint, cfg):
    h = {"X-Maint-Key": cfg.maint_key}
    for path in ["/nope", "/v1/tickets/1000/x"]:
        r = maint.get(path, headers=h)
        assert r.status_code == 404 and r.is_json
    r = maint.post("/v1/tickets/1000", headers=h, data="x")
    assert r.status_code == 405 and r.is_json


def test_tickets_are_not_writable(maint, cfg):
    h = {"X-Maint-Key": cfg.maint_key}
    for method in ("put", "delete", "patch"):
        assert getattr(maint, method)("/v1/tickets/1000", headers=h).status_code == 405
    assert cfg.flag_backoffice in maint.get("/v1/tickets/1000", headers=h).get_data(as_text=True)
