"""Front door: a day of sshd/VPN auth log with one credential-stuffing break-in."""
from __future__ import annotations

import gzip
import io
import random
from datetime import datetime, timedelta
from pathlib import Path

from lib.canon import ATTACKER_IP, SEED, STAFF, T0, VICTIM_USER
from lib.config import Flags

DAY_START = datetime(2026, 12, 10, 0, 0, tzinfo=T0.tzinfo)
HOST = "vpn-gw01"
TOTAL_LINES = 205_000
NOISE_POOL = 128
ATTACKER_FAILS = 950
DECOY_BRUTE_IP = "203.0.113.99"
DECOY_BRUTE_FAILS = 1300
_HEX = "0123456789abcdef"
_GUESS_USERS = ["admin", "root", "backup", "deploy", "oracle", "test", "pi", "ubuntu",
                "svc_bakery", "svc_pos", "guest", "ftpuser", "postgres", "jenkins"]


def _decoy(rng: random.Random) -> str:
    """A session id in the same 24-hex format as the real one."""
    return "".join(rng.choice(_HEX) for _ in range(24))


def _ts(offset: float) -> datetime:
    return DAY_START + timedelta(seconds=offset)


def _weighted_day_offset(rng: random.Random) -> float:
    """Staff traffic: busy 05:00-18:00, thin overnight."""
    if rng.random() < 0.85:
        return rng.uniform(5 * 3600, 18 * 3600)
    return rng.uniform(0, 86400)


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    rng = random.Random(seed)
    body = flags.body("front_door")
    events: list[tuple[float, int, str]] = []  # (offset, tiebreak, text-without-timestamp-or-session)
    n = 0

    def add(offset: float, text: str, session: str | None = None) -> None:
        nonlocal n
        n += 1
        events.append((offset, n, text + " session=" + (session or noise())))

    pool = [_decoy(rng) for _ in range(NOISE_POOL)]

    def noise() -> str:
        return pool[rng.randrange(NOISE_POOL)]

    def pid() -> int:
        return rng.randint(2200, 2400)

    def port() -> int:
        return rng.randint(50000, 50400)

    internal = [f"10.20.{rng.randint(1, 8)}.{rng.randint(2, 250)}" for _ in range(60)]
    residential = [f"198.51.100.{rng.randint(2, 250)}" for _ in range(80)]
    scanners = [f"203.0.113.{i}" for i in range(2, 250) if f"203.0.113.{i}" not in (ATTACKER_IP, DECOY_BRUTE_IP)]
    scanners += [f"198.51.100.{rng.randint(2, 250)}" for _ in range(40)]
    users = [p["user"] for p in STAFF]

    # Attack: credential stuffing from ATTACKER_IP, one success as the victim.
    t_start = (T0 - DAY_START).total_seconds() + 20
    t_end = t_start + 300
    for _ in range(ATTACKER_FAILS):
        off = rng.uniform(t_start, t_end)
        if rng.random() < 0.7:
            u = rng.choice(users)
            add(off, f"{HOST} sshd[{pid()}]: Failed password for {u} from {ATTACKER_IP} port {port()} ssh2")
        else:
            u = rng.choice(_GUESS_USERS)
            add(off, f"{HOST} sshd[{pid()}]: Failed password for invalid user {u} from {ATTACKER_IP} port {port()} ssh2")
    t_ok = t_end + 7.0
    add(t_ok, f"{HOST} sshd[{pid()}]: Accepted password for {VICTIM_USER} from {ATTACKER_IP} port {port()} ssh2", body)
    add(t_ok + 1, f"{HOST} sshd[{pid()}]: pam_unix(sshd:session): session opened for user {VICTIM_USER} from {ATTACKER_IP}", body)
    add(t_ok + 1840, f"{HOST} sshd[{pid()}]: Disconnected from user {VICTIM_USER} {ATTACKER_IP} port {port()}", body)

    # Decoy: a louder brute-forcer that never gets in.
    for _ in range(DECOY_BRUTE_FAILS):
        u = rng.choice(_GUESS_USERS + users[:4])
        add(rng.uniform(3600, 80000), f"{HOST} sshd[{pid()}]: Failed password for invalid user {u} from {DECOY_BRUTE_IP} port {port()} ssh2")

    # Decoy: staff typos that end in a success from a normal address.
    for p in STAFF:
        ip = rng.choice(internal + residential)
        base = _weighted_day_offset(rng)
        sid = _decoy(rng)
        for k in range(rng.randint(1, 3)):
            add(base + k * 6, f"{HOST} sshd[{pid()}]: Failed password for {p['user']} from {ip} port {port()} ssh2", sid)
        add(base + 20, f"{HOST} sshd[{pid()}]: Accepted password for {p['user']} from {ip} port {port()} ssh2", sid)

    # Background until TOTAL_LINES: staff sessions plus internet noise.
    while n < TOTAL_LINES:
        r = rng.random()
        if r < 0.10:
            u = rng.choice(users)
            ip = rng.choice(internal + residential)
            base = _weighted_day_offset(rng)
            sid = _decoy(rng)
            add(base, f"{HOST} sshd[{pid()}]: Accepted password for {u} from {ip} port {port()} ssh2", sid)
            add(base + 1, f"{HOST} sshd[{pid()}]: pam_unix(sshd:session): session opened for user {u} from {ip}", sid)
            add(base + rng.uniform(300, 14000), f"{HOST} sshd[{pid()}]: Disconnected from user {u} {ip} port {port()}", sid)
        elif r < 0.55:
            ip = rng.choice(scanners)
            u = rng.choice(_GUESS_USERS)
            add(rng.uniform(0, 86400), f"{HOST} sshd[{pid()}]: Failed password for invalid user {u} from {ip} port {port()} ssh2")
        elif r < 0.80:
            ip = rng.choice(scanners)
            add(rng.uniform(0, 86400), f"{HOST} sshd[{pid()}]: Invalid user {rng.choice(_GUESS_USERS)} from {ip} port {port()}")
        else:
            ip = rng.choice(scanners)
            add(rng.uniform(0, 86400), f"{HOST} sshd[{pid()}]: Connection closed by authenticating user {rng.choice(users)} {ip} port {port()} [preauth]")

    events.sort(key=lambda e: (e[0], e[1]))
    buf = io.StringIO()
    for off, _, text in events:
        buf.write(f"{_ts(off):%b %d %H:%M:%S} {text}\n")

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "auth.log.gz"
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=9, mtime=0) as gz:
        gz.write(buf.getvalue().encode())
    path.write_bytes(raw.getvalue())
    return [path]
