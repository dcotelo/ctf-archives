"""Dummy-value fixtures. Never put real event values here."""
import os
import tempfile

import pytest

from hub.config import load_config

DUMMY_ENV = {
    "FLAG_PREFIX": "bsides",
    "FLAG_CAPTIVE": "bsides{dummy_captive}",
    "FLAG_AIRWAVES": "bsides{dummy_airwaves}",
    "FLAG_OPERATOR": "bsides{dummy_operator}",
    "FLAG_BACKOFFICE": "bsides{dummy_backoffice}",
    "CAPTIVE_USER": "guest",
    "CAPTIVE_PIN": "4242",
    "MAINT_KEY": "dummy-maint-key-0123456789",
    "MAIN_SSID": "BSides-Philly-CTF",
    "MAIN_IFACE": "wlan0",
    "AIRWAVES_IFACE": "wlan1",
    "AIRWAVES_MAX_BSS": "8",
    "PI_ADDR": "10.42.0.1",
}


def env_fixture(**overrides) -> str:
    """Write a dummy event.env (with overrides; None drops a key) and return its path."""
    values = {**DUMMY_ENV, **overrides}
    fd, path = tempfile.mkstemp(prefix="event-", suffix=".env")
    with os.fdopen(fd, "w") as fh:
        for key, value in values.items():
            if value is not None:
                fh.write(f"{key}={value}\n")
    return path


def cfg_fixture(**overrides):
    path = env_fixture(**overrides)
    try:
        return load_config(path)
    finally:
        os.unlink(path)


@pytest.fixture
def cfg():
    return cfg_fixture()
