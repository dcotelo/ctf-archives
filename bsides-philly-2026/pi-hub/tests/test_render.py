import pytest

from conftest import cfg_fixture, env_fixture
from hub.config import load_config
from hub.render import airwaves_ssids, render_dnsmasq, render_hostapd


def test_airwaves_chunks():
    s = airwaves_ssids("bsides{rf_l3aks_ev3rything}", max_bss=8)
    assert s[0].startswith("CTF-1-")
    assert "".join(x.split("-", 2)[2] for x in s) == "bsides{rf_l3aks_ev3rything}"
    assert all(len(x.encode()) <= 32 and len(x.split("-", 2)[2]) <= 12 for x in s)


def test_airwaves_too_long_raises():
    with pytest.raises(ValueError, match="AIRWAVES_MAX_BSS"):
        airwaves_ssids("bsides{" + "a" * 60 + "}", max_bss=2)


def test_hostapd_isolated_and_airwaves_unjoinable():
    cfg = cfg_fixture()
    files = render_hostapd(cfg)
    for text in files.values():
        assert text.count("ap_isolate=1") == text.count("\nssid=") + text.startswith("ssid=")
    aw = files[f"hostapd-{cfg.airwaves_iface}.conf"]
    assert "wpa=2" in aw and "CTF-1-" in aw


def test_multi_bss_radio_gets_aligned_local_bssids():
    # A vendor MAC with an odd last byte makes hostapd refuse multi-BSS, so a
    # radio with bss= sections must pin a bssid on every BSS.
    cfg = cfg_fixture()
    aw = render_hostapd(cfg)[f"hostapd-{cfg.airwaves_iface}.conf"]
    assert "\nbss=" in aw
    bssids = [l.split("=", 1)[1] for l in aw.splitlines() if l.startswith("bssid=")]
    assert len(bssids) == aw.count("\nssid=") + aw.startswith("ssid=")
    assert len(set(bssids)) == len(bssids)
    first = int(bssids[0].split(":")[0], 16)
    assert first & 0b10 and not first & 0b01  # locally administered, unicast
    assert bssids[0].endswith(":00")
    main = render_hostapd(cfg)[f"hostapd-{cfg.main_iface}.conf"]
    assert "bssid=" not in main  # single-BSS radio keeps its own MAC


def test_main_ssid_names_ctf():
    with pytest.raises(ValueError, match="MAIN_SSID"):
        load_config(env_fixture(MAIN_SSID="Venue-Guest"))


def test_dnsmasq_wildcard_no_logs():
    t = render_dnsmasq(cfg_fixture())
    assert "address=/#/10.42.0.1" in t
    assert "log-queries" not in t and "log-dhcp" not in t
    assert "dhcp-leasefile=/run/" in t


def test_dhcp_pool_and_lease():
    assert "dhcp-range=10.42.0.10,10.42.0.250,255.255.255.0,15m" in render_dnsmasq(cfg_fixture())


# --- beyond the plan's minimum: radio layout and config validation ---

def test_main_ap_is_open_5ghz_and_airwaves_24ghz():
    cfg = cfg_fixture()
    files = render_hostapd(cfg)
    main = files[f"hostapd-{cfg.main_iface}.conf"]
    assert "hw_mode=a" in main and "channel=36" in main and "country_code=US" in main
    assert "ieee80211n=1" in main and "wpa=" not in main
    assert f"\nssid={cfg.main_ssid}\n" in main
    aw = files[f"hostapd-{cfg.airwaves_iface}.conf"]
    assert "hw_mode=g" in aw and cfg.main_ssid not in aw
    assert aw.count("wpa=2") == aw.count("\nssid=")


def test_airwaves_passphrases_random_and_distinct():
    cfg = cfg_fixture()
    a = render_hostapd(cfg)[f"hostapd-{cfg.airwaves_iface}.conf"]
    b = render_hostapd(cfg)[f"hostapd-{cfg.airwaves_iface}.conf"]
    pa = [l for l in a.splitlines() if l.startswith("wpa_passphrase=")]
    pb = [l for l in b.splitlines() if l.startswith("wpa_passphrase=")]
    assert pa and len(set(pa)) == len(pa) and set(pa).isdisjoint(pb)
    assert all(len(l.split("=", 1)[1]) == 32 for l in pa)


def test_shared_iface_one_file_main_first():
    cfg = cfg_fixture(AIRWAVES_IFACE="wlan0")
    files = render_hostapd(cfg)
    assert list(files) == ["hostapd-wlan0.conf"]
    text = files["hostapd-wlan0.conf"]
    assert text.index(f"ssid={cfg.main_ssid}") < text.index("ssid=CTF-1-")
    assert text.count("ap_isolate=1") == text.count("\nssid=")


@pytest.mark.parametrize("key,value", [
    ("FLAG_CAPTIVE", "flag{wrong_prefix}"),
    ("FLAG_AIRWAVES", "bsides{has space}"),
    ("FLAG_BACKOFFICE", None),
    ("AIRWAVES_MAX_BSS", "many"),
    ("PI_ADDR", "10.42.0.999"),
    ("CAPTIVE_PIN", ""),
])
def test_bad_values_name_the_key(key, value):
    with pytest.raises(ValueError, match=key):
        load_config(env_fixture(**{key: value}))


def test_pi_addr_defaults():
    assert cfg_fixture(PI_ADDR=None).pi_addr == "10.42.0.1"
