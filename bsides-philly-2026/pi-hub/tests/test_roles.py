"""Least privilege: each process loads, and render hands it, only its role's keys."""
import os
import stat

import pytest

from conftest import DUMMY_ENV, cfg_fixture, env_fixture
from hub.config import FLAG_KEYS, REQUIRED, ROLE_KEYS, config_from_env, load_config
from hub.render import ROLE_ENV_FILES, main as render_main

ALL_SECRETS = FLAG_KEYS + ("CAPTIVE_USER", "CAPTIVE_PIN", "MAINT_KEY")
EXPECTED_ROLE_FILES = {
    "portal.env": {"FLAG_PREFIX", "FLAG_CAPTIVE", "CAPTIVE_USER", "CAPTIVE_PIN", "PI_ADDR"},
    "backoffice-web.env": {"CAPTIVE_USER", "CAPTIVE_PIN", "MAINT_KEY", "PI_ADDR"},
    "backoffice-maint.env": {"FLAG_PREFIX", "FLAG_BACKOFFICE", "MAINT_KEY", "PI_ADDR"},
}


def only(role, **extra):
    env = {k: DUMMY_ENV[k] for k in ROLE_KEYS[role]}
    env.update(extra)
    return env


@pytest.mark.parametrize("role", sorted(ROLE_KEYS))
def test_role_loads_with_only_its_keys(role):
    full = cfg_fixture()
    scoped = config_from_env(only(role), role=role)
    for key in ROLE_KEYS[role]:
        assert getattr(scoped, key.lower()) == getattr(full, key.lower())
    assert scoped.pi_addr == "10.42.0.1"


def test_role_none_still_requires_everything():
    with pytest.raises(ValueError, match="FLAG_AIRWAVES"):
        config_from_env(only("portal"))


@pytest.mark.parametrize("role", sorted(ROLE_KEYS))
def test_missing_role_key_names_it(role):
    for key in ROLE_KEYS[role]:
        env = only(role)
        del env[key]
        with pytest.raises(ValueError, match=key):
            config_from_env(env, role=role)
        env[key] = ""
        with pytest.raises(ValueError, match=key):
            config_from_env(env, role=role)


@pytest.mark.parametrize("role", sorted(ROLE_KEYS))
def test_role_drops_other_roles_secrets(role):
    scoped = config_from_env({**DUMMY_ENV, "PATH": "/usr/bin"}, role=role)
    for key in ALL_SECRETS:
        value = getattr(scoped, key.lower())
        if key in ROLE_KEYS[role]:
            assert value == DUMMY_ENV[key]
        else:
            assert value == ""
    # Radio settings are not any running process's business either.
    assert scoped.main_ssid == "" and scoped.airwaves_max_bss == 0


def test_no_role_gets_airwaves_or_operator():
    for keys in ROLE_KEYS.values():
        assert "FLAG_AIRWAVES" not in keys and "FLAG_OPERATOR" not in keys


@pytest.mark.parametrize("role,key,value", [
    ("portal", "FLAG_CAPTIVE", "flag{wrong_prefix}"),
    ("portal", "CAPTIVE_PIN", "42 42"),
    ("maint", "FLAG_BACKOFFICE", "bsides{has space}"),
    ("maint", "MAINT_KEY", "a key"),
    ("web", "CAPTIVE_USER", "gu est"),
    ("web", "PI_ADDR", "10.42.0.999"),
])
def test_role_applies_the_same_rules(role, key, value):
    with pytest.raises(ValueError, match=key):
        config_from_env(only(role, **{key: value}), role=role)


def test_role_ignores_bad_keys_it_does_not_load():
    # A broken radio setting must not stop the portal: it never reads it.
    env = only("portal", MAIN_SSID="Free-WiFi", FLAG_BACKOFFICE="garbage")
    assert config_from_env(env, role="portal").flag_backoffice == ""


def test_unknown_role():
    with pytest.raises(ValueError, match="role"):
        config_from_env(DUMMY_ENV, role="hostapd")


def test_load_config_role_from_file():
    path = env_fixture()
    try:
        scoped = load_config(path, role="web")
    finally:
        os.unlink(path)
    assert scoped.maint_key == DUMMY_ENV["MAINT_KEY"]
    assert all(getattr(scoped, k.lower()) == "" for k in FLAG_KEYS)


def test_full_load_unchanged():
    cfg = cfg_fixture()
    for key in REQUIRED:
        assert str(getattr(cfg, key.lower())) == DUMMY_ENV[key]
    assert config_from_env(DUMMY_ENV, role=None) == cfg


def test_render_writes_role_env_files(tmp_path):
    src = env_fixture()
    out = tmp_path / "rendered"
    try:
        assert render_main([src, str(out)]) == 0
    finally:
        os.unlink(src)
    assert set(ROLE_ENV_FILES.values()) == set(EXPECTED_ROLE_FILES)
    for name, expected in EXPECTED_ROLE_FILES.items():
        path = out / name
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        lines = path.read_text().splitlines()
        pairs = dict(line.split("=", 1) for line in lines)
        assert len(pairs) == len(lines)
        assert set(pairs) == expected
        assert "FLAG_AIRWAVES" not in pairs and "FLAG_OPERATOR" not in pairs
        # Nor their values under some other name.
        text = path.read_text()
        assert DUMMY_ENV["FLAG_AIRWAVES"] not in text and DUMMY_ENV["FLAG_OPERATOR"] not in text
        for key, value in pairs.items():
            assert value == DUMMY_ENV[key]


def test_rendered_role_files_load_as_their_role(tmp_path):
    src = env_fixture()
    try:
        render_main([src, str(tmp_path)])
    finally:
        os.unlink(src)
    for role, name in ROLE_ENV_FILES.items():
        load_config(str(tmp_path / name), role=role)


def test_rerender_tightens_existing_file_mode(tmp_path):
    stale = tmp_path / "portal.env"
    stale.write_text("old\n")
    stale.chmod(0o644)
    src = env_fixture()
    try:
        render_main([src, str(tmp_path)])
    finally:
        os.unlink(src)
    assert stat.S_IMODE(stale.stat().st_mode) == 0o600
