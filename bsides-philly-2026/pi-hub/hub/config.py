"""Load and validate event.env, the one file that holds every event secret."""
from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass

REQUIRED = (
    "FLAG_PREFIX", "FLAG_CAPTIVE", "FLAG_AIRWAVES", "FLAG_OPERATOR", "FLAG_BACKOFFICE",
    "CAPTIVE_USER", "CAPTIVE_PIN", "MAINT_KEY",
    "MAIN_SSID", "MAIN_IFACE", "AIRWAVES_IFACE", "AIRWAVES_MAX_BSS",
)
FLAG_KEYS = ("FLAG_CAPTIVE", "FLAG_AIRWAVES", "FLAG_OPERATOR", "FLAG_BACKOFFICE")
# Least privilege: each long-running process loads only these keys, and a
# role-scoped Config leaves every other field empty even when the environment
# carries it. PI_ADDR is optional (it defaults) and is not a secret.
# FLAG_AIRWAVES and FLAG_OPERATOR belong to no role: render turns the first into
# SSIDs at install time and the second only exists on printed slips.
ROLE_KEYS = {
    "portal": ("FLAG_PREFIX", "FLAG_CAPTIVE", "CAPTIVE_USER", "CAPTIVE_PIN"),
    "web": ("CAPTIVE_USER", "CAPTIVE_PIN", "MAINT_KEY"),
    "maint": ("FLAG_PREFIX", "FLAG_BACKOFFICE", "MAINT_KEY"),
}
SECRET_KEYS = ("CAPTIVE_USER", "CAPTIVE_PIN", "MAINT_KEY")
DEFAULT_PI_ADDR = "10.42.0.1"
IFACE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")


@dataclass(frozen=True)
class Config:
    flag_prefix: str = ""
    flag_captive: str = ""
    flag_airwaves: str = ""
    flag_operator: str = ""
    flag_backoffice: str = ""
    captive_user: str = ""
    captive_pin: str = ""
    maint_key: str = ""
    main_ssid: str = ""
    main_iface: str = ""
    airwaves_iface: str = ""
    airwaves_max_bss: int = 0
    pi_addr: str = DEFAULT_PI_ADDR
    # 0: every Airwaves SSID is its own BSS. >0: one BSS whose SSID cycles
    # through the list every N seconds (radios that allow one AP at a time).
    airwaves_rotate_seconds: int = 0


def parse_env(path: str) -> dict[str, str]:
    """KEY=VALUE lines; blank lines and # comments skipped; one layer of quotes stripped."""
    values: dict[str, str] = {}
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[key] = value
    return values


def load_config(path: str, role: str | None = None) -> Config:
    """role None: every key in REQUIRED (render, install). A role: ROLE_KEYS[role] only."""
    return _validate(parse_env(path), path, role)


def config_from_env(environ: Mapping[str, str], role: str | None = None) -> Config:
    """Same keys and checks as load_config, read from a process environment."""
    return _validate(environ, "the environment", role)


def _validate(env: Mapping[str, str], source: str, role: str | None = None) -> Config:
    if role is not None:
        if role not in ROLE_KEYS:
            raise ValueError(f"unknown role {role!r}")
        return _validate_role(env, source, ROLE_KEYS[role])

    for key in REQUIRED:
        if not env.get(key):
            raise ValueError(f"{key} is missing or empty in {source}")

    prefix = env["FLAG_PREFIX"]
    _check_flags(env, prefix, FLAG_KEYS)

    ssid = env["MAIN_SSID"]
    if "CTF" not in ssid:
        raise ValueError("MAIN_SSID must contain CTF so nobody mistakes it for venue Wi-Fi")
    if len(ssid.encode()) > 32 or not ssid.isprintable():
        raise ValueError("MAIN_SSID must be printable and at most 32 bytes")

    for key in ("MAIN_IFACE", "AIRWAVES_IFACE"):
        if not IFACE_RE.fullmatch(env[key]):
            raise ValueError(f"{key} is not a valid interface name")

    try:
        max_bss = int(env["AIRWAVES_MAX_BSS"])
    except ValueError:
        raise ValueError("AIRWAVES_MAX_BSS must be an integer") from None
    if max_bss < 1:
        raise ValueError("AIRWAVES_MAX_BSS must be at least 1")

    try:
        rotate = int(env.get("AIRWAVES_ROTATE_SECONDS") or "0")
    except ValueError:
        raise ValueError("AIRWAVES_ROTATE_SECONDS must be an integer") from None
    if rotate != 0 and not 5 <= rotate <= 600:
        raise ValueError("AIRWAVES_ROTATE_SECONDS must be 0 (off) or 5-600")
    if rotate and env["MAIN_IFACE"] == env["AIRWAVES_IFACE"]:
        raise ValueError("AIRWAVES_ROTATE_SECONDS needs a separate AIRWAVES_IFACE radio")

    pi_addr = _pi_addr(env)
    _check_secrets(env, SECRET_KEYS)

    return Config(
        flag_prefix=prefix,
        flag_captive=env["FLAG_CAPTIVE"],
        flag_airwaves=env["FLAG_AIRWAVES"],
        flag_operator=env["FLAG_OPERATOR"],
        flag_backoffice=env["FLAG_BACKOFFICE"],
        captive_user=env["CAPTIVE_USER"],
        captive_pin=env["CAPTIVE_PIN"],
        maint_key=env["MAINT_KEY"],
        main_ssid=ssid,
        main_iface=env["MAIN_IFACE"],
        airwaves_iface=env["AIRWAVES_IFACE"],
        airwaves_max_bss=max_bss,
        pi_addr=pi_addr,
        airwaves_rotate_seconds=rotate,
    )


def _check_flags(env: Mapping[str, str], prefix: str, keys: tuple[str, ...]) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_]+", prefix):
        raise ValueError("FLAG_PREFIX must be letters, digits or _")
    flag_re = re.compile(rf"^{re.escape(prefix)}\{{[^{{}}\s]+\}}$")
    for key in keys:
        if not flag_re.fullmatch(env[key]):
            raise ValueError(f"{key} must look like {prefix}{{...}} with no spaces or braces inside")


def _check_secrets(env: Mapping[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if any(c.isspace() for c in env[key]):
            raise ValueError(f"{key} must not contain whitespace")


def _pi_addr(env: Mapping[str, str]) -> str:
    pi_addr = env.get("PI_ADDR") or DEFAULT_PI_ADDR
    try:
        ipaddress.IPv4Address(pi_addr)
    except ValueError:
        raise ValueError("PI_ADDR must be an IPv4 address") from None
    return pi_addr


def _validate_role(env: Mapping[str, str], source: str, keys: tuple[str, ...]) -> Config:
    """The full rules, applied to one role's keys; every other key is ignored."""
    for key in keys:
        if not env.get(key):
            raise ValueError(f"{key} is missing or empty in {source}")
    flags = tuple(k for k in FLAG_KEYS if k in keys)
    if flags:
        _check_flags(env, env["FLAG_PREFIX"], flags)
    _check_secrets(env, tuple(k for k in SECRET_KEYS if k in keys))
    fields = {key.lower(): env[key] for key in keys}
    return Config(**fields, pi_addr=_pi_addr(env))
