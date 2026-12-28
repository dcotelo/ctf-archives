"""Containers and systemd get event.env as environment variables, not a file."""
import pytest

from conftest import DUMMY_ENV, cfg_fixture
from hub.config import config_from_env


def test_environment_matches_file():
    assert config_from_env({**DUMMY_ENV, "BIND_ADDR": "0.0.0.0", "PATH": "/usr/bin"}) == cfg_fixture()


def test_environment_validates_like_file():
    with pytest.raises(ValueError, match="MAIN_SSID"):
        config_from_env({**DUMMY_ENV, "MAIN_SSID": "Free-WiFi"})
    env = dict(DUMMY_ENV)
    del env["MAINT_KEY"]
    with pytest.raises(ValueError, match="MAINT_KEY"):
        config_from_env(env)
