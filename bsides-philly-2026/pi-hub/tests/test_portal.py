import pytest

from portal.app import create_app

PROBES = ["/hotspot-detect.html", "/library/test/success.html", "/generate_204",
          "/gen_204", "/connecttest.txt", "/ncsi.txt"]


@pytest.fixture
def client(cfg):
    return create_app(cfg).test_client()


def test_probes_redirect_to_portal(client):
    for p in ["/hotspot-detect.html", "/generate_204", "/connecttest.txt"]:
        r = client.get(p, headers={"Host": "captive.apple.com"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/")


def test_login_page_points_to_sign_not_creds(client, cfg):
    body = client.get("/").get_data(as_text=True)
    assert "sign" in body.lower()
    assert cfg.captive_pin not in body and cfg.captive_user not in body
    assert "<script" not in body
    assert "BSides Philly CTF" in body and "no personal data" in body.lower()


def test_wrong_login_no_flag(client, cfg):
    r = client.post("/login", data={"user": cfg.captive_user, "pin": "0000"})
    assert cfg.flag_captive not in r.get_data(as_text=True)


def test_right_login_shows_flag(client, cfg):
    r = client.post("/login", data={"user": f"  {cfg.captive_user.upper()} ", "pin": cfg.captive_pin})
    assert cfg.flag_captive in r.get_data(as_text=True)


def test_probe_never_success_after_login(client, cfg):
    client.post("/login", data={"user": cfg.captive_user, "pin": cfg.captive_pin})
    assert "Success" not in client.get("/hotspot-detect.html").get_data(as_text=True)


# --- beyond the plan's minimum ---

def test_every_probe_redirects_on_any_host(client):
    for p in PROBES:
        for host in ["captive.apple.com", "connectivitycheck.gstatic.com", "www.msftconnecttest.com"]:
            r = client.get(p, headers={"Host": host})
            assert r.status_code == 302, (p, host)
            assert r.headers["Location"] == "http://10.42.0.1/"


def test_unknown_path_and_host_show_portal(client):
    r = client.get("/some/random/page", headers={"Host": "example.com"})
    assert r.status_code == 302 and r.headers["Location"] == "http://10.42.0.1/"


def test_root_any_host_is_login_form(client):
    r = client.get("/", headers={"Host": "example.com"})
    assert r.status_code == 200 and 'action="/login"' in r.get_data(as_text=True)


def test_pin_is_exact(client, cfg):
    for pin in [f" {cfg.captive_pin}", cfg.captive_pin + "0", ""]:
        r = client.post("/login", data={"user": cfg.captive_user, "pin": pin})
        assert cfg.flag_captive not in r.get_data(as_text=True)


def test_missing_fields_no_500(client, cfg):
    for data in [{}, {"user": cfg.captive_user}, {"pin": cfg.captive_pin}]:
        r = client.post("/login", data=data)
        assert r.status_code < 500 and cfg.flag_captive not in r.get_data(as_text=True)


def test_flag_page_points_to_back_office_without_js(client, cfg):
    body = client.post("/login", data={"user": cfg.captive_user, "pin": cfg.captive_pin}).get_data(as_text=True)
    assert "http://10.42.0.1:8080" in body and "<script" not in body
    assert cfg.flag_backoffice not in body and cfg.maint_key not in body


def test_no_cookies_set(client, cfg):
    r = client.post("/login", data={"user": cfg.captive_user, "pin": cfg.captive_pin})
    assert "Set-Cookie" not in r.headers
