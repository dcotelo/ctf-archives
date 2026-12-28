import json
import os

import pytest

from conftest import cfg_fixture, env_fixture
from hub import render
from hub.rotate import commands, load_plan, rotate

ROT = {"AIRWAVES_ROTATE_SECONDS": "20", "FLAG_AIRWAVES": "bsides{rf_l3aks_ev3rything}"}


def test_rotation_renders_one_bss_and_a_plan():
    cfg = cfg_fixture(**ROT)
    aw = render.render_hostapd(cfg)[f"hostapd-{cfg.airwaves_iface}.conf"]
    assert "\nbss=" not in aw and "bssid=" not in aw
    plan = render.rotation_plan(cfg)
    assert plan["iface"] == cfg.airwaves_iface and plan["interval"] == 20
    assert "".join(s.split("-", 2)[2] for s in plan["ssids"]) == cfg.flag_airwaves
    assert f"ssid={plan['ssids'][0]}\n" in aw  # on air first, before the rotator runs


def test_rotation_ignores_max_bss():
    # The point of rotating: a radio with one AP slot still carries every piece.
    cfg = cfg_fixture(AIRWAVES_MAX_BSS="1", **ROT)
    assert len(render.rotation_plan(cfg)["ssids"]) == 3


def test_no_rotation_no_plan():
    assert render.rotation_plan(cfg_fixture()) is None


@pytest.mark.parametrize("value", ["4", "601", "-1", "soon"])
def test_rotate_seconds_bounds(value):
    with pytest.raises(ValueError, match="AIRWAVES_ROTATE_SECONDS"):
        cfg_fixture(AIRWAVES_ROTATE_SECONDS=value)


def test_rotation_needs_its_own_radio():
    with pytest.raises(ValueError, match="separate AIRWAVES_IFACE"):
        cfg_fixture(AIRWAVES_IFACE="wlan0", **ROT)


def test_main_writes_plan_then_removes_it_when_off(tmp_path):
    on = env_fixture(**ROT)
    off = env_fixture()
    try:
        assert render.main([on, str(tmp_path)]) == 0
        path = tmp_path / render.ROTATION_FILE
        assert oct(path.stat().st_mode & 0o777) == "0o600"
        assert load_plan(str(path))["interval"] == 20
        assert render.main([off, str(tmp_path)]) == 0
        assert not path.exists()
    finally:
        os.unlink(on)
        os.unlink(off)


def test_rotate_cycles_in_order_with_interval():
    plan = {"iface": "wlair", "interval": 20, "ssids": ["CTF-1-a", "CTF-2-b"]}
    calls, sleeps = [], []
    rotate(plan, run=lambda a: calls.append(list(a)) or True, sleep=sleeps.append, ticks=3)
    shown = [c[-1] for c in calls if c[-3:-1] == ["set", "ssid"]]
    assert shown == ["CTF-1-a", "CTF-2-b", "CTF-1-a"]
    assert sleeps == [20, 20, 20]
    assert [c[-1] for c in calls[:3]] == ["CTF-1-a", "disable", "enable"]


def test_rotate_failure_logs_index_not_ssid_and_keeps_going():
    plan = {"iface": "wlair", "interval": 5, "ssids": ["CTF-1-secret", "CTF-2-piece"]}
    logs = []
    rotate(plan, run=lambda a: False, sleep=lambda s: None, log=logs.append, ticks=2)
    assert len(logs) == 2
    assert not any("secret" in m or "piece" in m or "CTF-" in m for m in logs)
    assert "1/2" in logs[0] and "2/2" in logs[1]


def test_commands_pass_ssid_as_one_argv_item():
    argv = commands("wlair", "CTF-1-a b;$(x)")[0]
    assert argv[-1] == "CTF-1-a b;$(x)" and argv[0].endswith("hostapd_cli")


@pytest.mark.parametrize("plan", [
    {"iface": "wlair", "interval": 20, "ssids": []},
    {"iface": "wlair", "interval": 0, "ssids": ["a"]},
    {"iface": "", "interval": 20, "ssids": ["a"]},
])
def test_load_plan_rejects_bad(tmp_path, plan):
    p = tmp_path / "p.json"
    p.write_text(json.dumps(plan))
    with pytest.raises(ValueError):
        load_plan(str(p))
