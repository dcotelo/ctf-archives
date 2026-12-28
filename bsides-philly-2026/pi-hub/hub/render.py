"""Render hostapd and dnsmasq configs from a Config.

Radio layout: the main SSID is open on 5 GHz; the Airwaves BSSes are 2.4 GHz
WPA2 with a random passphrase per render, so they show in a phone's list but
nobody can join them. Every BSS isolates its clients (ap_isolate=1).
"""
from __future__ import annotations

import ipaddress
import json
import secrets
import string
import sys

from hub.config import ROLE_KEYS, Config, load_config

COUNTRY = "US"
MAIN_RADIO = {"hw_mode": "a", "channel": "36"}
AIRWAVES_RADIO = {"hw_mode": "g", "channel": "6"}
SSID_MAX_BYTES = 32
BSSID_BASE = "02:42:53:00:00:"
# A rotating name repeats every len(list) * interval; past 8 a player waits too long.
ROTATION_MAX_SSIDS = 8
ROTATION_FILE = "airwaves-rotation.json"
PASS_ALPHABET = string.ascii_letters + string.digits
# One env file per process, holding only that role's keys (hub.config.ROLE_KEYS)
# plus PI_ADDR, which the portal unit's ExecStart and every Config need.
ROLE_ENV_FILES = {
    "portal": "portal.env",
    "web": "backoffice-web.env",
    "maint": "backoffice-maint.env",
}


def airwaves_ssids(flag: str, max_bss: int, chunk: int = 12) -> list[str]:
    """Split the flag into CTF-<n>-<chunk> names, in order, one per BSS."""
    parts = [flag[i:i + chunk] for i in range(0, len(flag), chunk)]
    if len(parts) > max_bss:
        raise ValueError(
            f"Airwaves flag needs {len(parts)} SSIDs but AIRWAVES_MAX_BSS allows {max_bss}"
        )
    names = [f"CTF-{n}-{part}" for n, part in enumerate(parts, start=1)]
    for name in names:
        if len(name.encode()) > SSID_MAX_BYTES or not name.isprintable():
            raise ValueError(f"Airwaves SSID {name!r} is not printable or exceeds 32 bytes")
    return names


def _radio(iface: str, radio: dict[str, str]) -> list[str]:
    lines = [
        f"interface={iface}",
        "driver=nl80211",
        "ctrl_interface=/run/hostapd",
        f"country_code={COUNTRY}",
        "ieee80211d=1",
        f"hw_mode={radio['hw_mode']}",
        f"channel={radio['channel']}",
        "ieee80211n=1",
        "wmm_enabled=1",
        # hostapd logs station MACs at info level; keep it to warnings only.
        "logger_syslog=-1",
        "logger_syslog_level=3",
        "logger_stdout=-1",
        "logger_stdout_level=3",
    ]
    if radio["hw_mode"] == "a":
        lines.append("ieee80211h=0")
    return lines


def _open_bss(ssid: str) -> list[str]:
    return [f"ssid={ssid}", "auth_algs=1", "ignore_broadcast_ssid=0", "ap_isolate=1"]


def _locked_bss(ssid: str) -> list[str]:
    passphrase = "".join(secrets.choice(PASS_ALPHABET) for _ in range(32))
    return [
        f"ssid={ssid}",
        "auth_algs=1",
        "ignore_broadcast_ssid=0",
        "ap_isolate=1",
        "wpa=2",
        "wpa_key_mgmt=WPA-PSK",
        "rsn_pairwise=CCMP",
        f"wpa_passphrase={passphrase}",
    ]


def _bssid(n: int) -> str:
    # hostapd needs the radio's base address aligned to the BSS block
    # (addr AND mask == addr); a vendor MAC ending in an odd byte fails that.
    # Locally administered, unicast; a base ending in 00 is aligned for any block.
    return f"{BSSID_BASE}{n:02x}"


def _join(radio: list[str], first: list[str], extra: list[tuple[str, list[str]]]) -> str:
    lines = radio + first
    if extra:
        lines.append(f"bssid={_bssid(0)}")
    for n, (bss_iface, bss) in enumerate(extra, start=1):
        lines += ["", f"bss={bss_iface}", f"bssid={_bssid(n)}"] + bss
    return "\n".join(lines) + "\n"


def render_hostapd(cfg: Config) -> dict[str, str]:
    """Return {"hostapd-<iface>.conf": contents}; one file per radio, main BSS first."""
    main_iface, aw_iface = cfg.main_iface, cfg.airwaves_iface
    shared = main_iface == aw_iface
    # On a shared radio the main BSS takes one of the AIRWAVES_MAX_BSS slots.
    aw_slots = cfg.airwaves_max_bss - 1 if shared else cfg.airwaves_max_bss
    if cfg.airwaves_rotate_seconds:
        aw_slots = ROTATION_MAX_SSIDS
    aw_bsses = [_locked_bss(s) for s in airwaves_ssids(cfg.flag_airwaves, aw_slots)]

    if shared:
        # One radio, one channel: Airwaves follow the main BSS onto 5 GHz.
        extra = [(f"{main_iface}_{n}", b) for n, b in enumerate(aw_bsses, start=1)]
        return {
            f"hostapd-{main_iface}.conf": _join(
                _radio(main_iface, MAIN_RADIO), _open_bss(cfg.main_ssid), extra
            )
        }

    if cfg.airwaves_rotate_seconds:
        # One BSS; hub.rotate cycles its SSID through rotation_plan()'s list.
        aw_bsses = aw_bsses[:1]
    aw_extra = [(f"{aw_iface}_{n}", b) for n, b in enumerate(aw_bsses[1:], start=1)]
    return {
        f"hostapd-{main_iface}.conf": _join(
            _radio(main_iface, MAIN_RADIO), _open_bss(cfg.main_ssid), []
        ),
        f"hostapd-{aw_iface}.conf": _join(
            _radio(aw_iface, AIRWAVES_RADIO), aw_bsses[0], aw_extra
        ),
    }


def rotation_plan(cfg: Config) -> dict | None:
    """What hub.rotate cycles, or None when every SSID has its own BSS."""
    if not cfg.airwaves_rotate_seconds:
        return None
    return {
        "iface": cfg.airwaves_iface,
        "interval": cfg.airwaves_rotate_seconds,
        "ssids": airwaves_ssids(cfg.flag_airwaves, ROTATION_MAX_SSIDS),
    }


def render_dnsmasq(cfg: Config) -> str:
    """DHCP on the main interface only; every DNS name answers with the Pi; no logs."""
    net = ipaddress.IPv4Network(f"{cfg.pi_addr}/24", strict=False)
    base = str(net.network_address).rsplit(".", 1)[0]
    lines = [
        f"interface={cfg.main_iface}",
        "bind-interfaces",
        "no-resolv",
        "no-hosts",
        "no-poll",
        f"address=/#/{cfg.pi_addr}",
        f"dhcp-range={base}.10,{base}.250,{net.netmask},15m",
        f"dhcp-option=option:router,{cfg.pi_addr}",
        f"dhcp-option=option:dns-server,{cfg.pi_addr}",
        # RFC 8910 captive-portal URI: newer iOS/Android open the portal from this.
        f"dhcp-option=114,http://{cfg.pi_addr}/",
        "dhcp-authoritative",
        "dhcp-leasefile=/run/dnsmasq/hub.leases",
        "quiet-dhcp",
        "quiet-dhcp6",
        "quiet-ra",
    ]
    return "\n".join(lines) + "\n"


def render_role_envs(cfg: Config) -> dict[str, str]:
    """Return {"<role file>.env": "KEY=VALUE" lines}, one file per long-running process."""
    files = {}
    for role, name in ROLE_ENV_FILES.items():
        keys = ROLE_KEYS[role] + ("PI_ADDR",)
        files[name] = "".join(f"{key}={getattr(cfg, key.lower())}\n" for key in keys)
    return files


def main(argv: list[str]) -> int:
    """python -m hub.render <event.env> <out-dir>: write hostapd-*.conf, dnsmasq-hub.conf
    and the per-role env files (portal.env, backoffice-web.env, backoffice-maint.env)."""
    import os

    if len(argv) != 2:
        print("usage: python -m hub.render <event.env> <out-dir>", file=sys.stderr)
        return 2
    cfg = load_config(argv[0])
    os.makedirs(argv[1], exist_ok=True)
    outputs = {
        **render_hostapd(cfg),
        "dnsmasq-hub.conf": render_dnsmasq(cfg),
        **render_role_envs(cfg),
    }
    plan = rotation_plan(cfg)
    rotation_path = os.path.join(argv[1], ROTATION_FILE)
    if plan:
        outputs[ROTATION_FILE] = json.dumps(plan) + "\n"
    elif os.path.exists(rotation_path):
        # The rotator unit starts only when this file exists; a stale one would
        # cycle names from an old flag.
        os.unlink(rotation_path)
    for name, text in outputs.items():
        path = os.path.join(argv[1], name)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        # O_CREAT's mode applies only to a new file; re-rendering must not keep a wider one.
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
