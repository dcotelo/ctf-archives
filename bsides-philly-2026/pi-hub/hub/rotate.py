"""Cycle the Airwaves BSS's SSID through the flag pieces.

    python -m hub.rotate /etc/bsides-hub/rendered/airwaves-rotation.json

The Airwaves radio can hold one AP at a time, so the pieces take turns:
`hostapd_cli set ssid` changes the running config and disable/enable restarts
the beacon with it (update_beacon alone leaves the old name on air). The SSIDs
are pieces of a flag: they go to hostapd_cli as argv and never to the log.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Callable, Sequence

HOSTAPD_CLI = "/usr/sbin/hostapd_cli"
CTRL_DIR = "/run/hostapd"

Runner = Callable[[Sequence[str]], bool]


def load_plan(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        plan = json.load(fh)
    ssids, interval = plan.get("ssids"), plan.get("interval")
    if not isinstance(ssids, list) or not ssids or not all(isinstance(s, str) and s for s in ssids):
        raise ValueError("rotation plan needs a non-empty ssids list")
    if not isinstance(interval, int) or interval < 1:
        raise ValueError("rotation plan needs a positive integer interval")
    if not isinstance(plan.get("iface"), str) or not plan["iface"]:
        raise ValueError("rotation plan needs an iface")
    return plan


def commands(iface: str, ssid: str) -> list[list[str]]:
    base = [HOSTAPD_CLI, "-p", CTRL_DIR, "-i", iface]
    return [base + ["set", "ssid", ssid], base + ["disable"], base + ["enable"]]


def run_cli(argv: Sequence[str]) -> bool:
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return out.returncode == 0 and out.stdout.strip().endswith("OK")


def show(iface: str, ssid: str, run: Runner = run_cli) -> bool:
    """Put one SSID on air; False if any step failed (hostapd restarting, say)."""
    for argv in commands(iface, ssid):
        if not run(argv):
            return False
    return True


def rotate(plan: dict, run: Runner = run_cli, sleep: Callable[[float], None] = time.sleep,
           log: Callable[[str], None] = print, ticks: int | None = None) -> None:
    """Show each SSID for `interval` seconds, in order, forever (or `ticks` times)."""
    ssids, iface, interval = plan["ssids"], plan["iface"], plan["interval"]
    i = n = 0
    while ticks is None or n < ticks:
        if not show(iface, ssids[i], run):
            # Log the index only: the name is a piece of the flag.
            log(f"rotate: could not show SSID {i + 1}/{len(ssids)} on {iface}; retrying")
        i = (i + 1) % len(ssids)
        n += 1
        sleep(interval)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m hub.rotate <airwaves-rotation.json>", file=sys.stderr)
        return 2
    plan = load_plan(argv[0])
    print(f"rotate: {len(plan['ssids'])} SSIDs on {plan['iface']} every {plan['interval']}s",
          flush=True)
    rotate(plan, log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
