"""The leak (chain step 2): DNS exfiltration of customers.csv in a capture.

The implant on the victim's workstation XORs customers.csv with the payload
label from step 1, base32-encodes it and sends it as the first label of A
queries to EXFIL_DOMAIN, the chunk's sequence number in the DNS transaction
id. Chunks go out of order, about one in seven is retransmitted, and a
telemetry agent on the same host sends an exfil-shaped stream to another zone
with overlapping transaction ids. The capture ships inside a ZipCrypto zip
whose password is the full step-1 flag.
"""
from __future__ import annotations

import base64
import random
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from scapy.layers.dns import DNS, DNSQR, DNSRR
from scapy.layers.inet import IP, UDP
from scapy.layers.l2 import Ether
from scapy.utils import PcapNgWriter

from challenges.patient_zero.facts import payload_label
from challenges.patient_zero.gen import VICTIM_SRC
from lib.canon import ATTACKER_IP, DOMAIN, EXFIL_DOMAIN, SEED, STAFF, T0
from lib.config import Flags
from lib.zipcrypto import write_zipcrypto

ARCHIVE = "leak.zip"
CAPTURE = "leak.pcapng"
DECOY_ZONE = "t.qsr-telemetry.example"
RESOLVER = "10.20.0.53"
ZIP_TIME = (2026, 12, 10, 20, 50, 0)
# Capture window, Thu 2026-12-10 evening ET.
START = datetime(2026, 12, 10, 19, 30, tzinfo=T0.tzinfo)
SPAN = 75 * 60
EXFIL_AT = START + timedelta(minutes=17, seconds=13)
N_CUSTOMERS = 320
N_BACKGROUND = 2600
RETRANSMIT_SHARE = 0.13

_FIRST = ["James", "Maria", "Kevin", "Aisha", "Tom", "Grace", "Luis", "Nina", "Sam", "Olga",
          "Derek", "Mei", "Patrick", "Rachel", "Omar", "Lena", "Frank", "Joy", "Carlos", "Wendy",
          "Ian", "Bianca", "Raj", "Tessa", "Hugo", "Dana", "Ken", "Ruth", "Andre", "Sara",
          "Leo", "Fatima", "Gus", "Helen", "Mark", "Ivy", "Noah", "Paula", "Zane", "Eve"]
_LAST = ["Smith", "Rossi", "Okafor", "Nguyen", "Kelly", "Ortiz", "Brown", "Cohen", "Walsh",
         "Park", "Russo", "Diaz", "Murphy", "Shah", "Novak", "Ward", "Lee", "Costa", "Byrne",
         "Hall", "Kim", "Silva", "Moore", "Fischer", "Greco", "Hayes", "Ali", "Young", "Ruiz",
         "Price", "Bell", "Quinn", "Ford", "Moran", "Patel", "Lynch", "Reyes", "Grant", "Cruz"]
_MAIL = ["mailbox.example", "phillymail.example", "schuylkillnet.example", "webpost.example"]
_NOTES = ["", "", "", "", "", "", "prefers rye", "wholesale account", "allergic: sesame",
          "birthday club", "catering contact", "do not email", "store pickup only",
          "gift card holder", "complained about late delivery"]
_INTERNAL = ["fs01", "mail", "pos", "intranet", "printer-ap", "erp", "vpn", "wiki", "time"]
_EXTERNAL = ["www.flourmill-supply.example", "api.paymentsgw.example", "time.ntp-pool.example",
             "updates.osvendor.example", "cdn.videostream.example", "login.officesuite.example",
             "outlook.officesuite.example", "news.phillynews.example", "maps.citymaps.example",
             "www.saltandlye.example", "static.socialfeed.example", "ocsp.certauthority.example",
             "telemetry.osvendor.example", "www.bankofdelaware.example", "fonts.webfonts.example",
             "api.weatherdesk.example", "www.searchengine.example", "shop.packaging-co.example"]
_TYPO = ["www.searchengnie.example", "intranet.pretzelworks.exmaple", "fs1." + DOMAIN]


def _mac(ip: str) -> str:
    return "02:00:" + ":".join(f"{int(o):02x}" for o in ip.split("."))


class _Cap:
    """Collects (time, packet) pairs; written sorted by time."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.items: list[tuple[int, int, object]] = []
        self.queries: list[tuple[int, int, int, str]] = []  # (us, order, txid, qname)

    def add(self, t: datetime, src: str, dst: str, sport: int, dport: int, dns: DNS) -> None:
        us = round(t.timestamp() * 1_000_000)
        p = (Ether(src=_mac(src), dst=_mac(dst))
             / IP(src=src, dst=dst, id=self.rng.randint(0, 0xFFFF), ttl=128 if src != RESOLVER else 64)
             / UDP(sport=sport, dport=dport) / dns)
        if not dns.qr:
            self.queries.append((us, len(self.items), dns.id, dns.qd[0].qname.decode().rstrip(".")))
        self.items.append((us, len(self.items), p))

    def exchange(self, t: datetime, host: str, txid: int, name: str, *, qtype: str = "A",
                 answer: str | None = None, rcode: int = 0, ttl: int = 300,
                 retries: int = 0) -> None:
        """A client query (plus `retries` resends of it) and the resolver's one reply."""
        sport = self.rng.randint(49152, 65535)
        query = DNS(id=txid, rd=1, qd=DNSQR(qname=name, qtype=qtype))
        for _ in range(retries):
            self.add(t, host, RESOLVER, sport, 53, query)
            t += timedelta(seconds=self.rng.uniform(1.0, 2.6))
        self.add(t, host, RESOLVER, sport, 53, query)
        an = [DNSRR(rrname=name, type="A", ttl=ttl, rdata=answer)] if answer else []
        reply = DNS(id=txid, qr=1, rd=1, ra=1, rcode=rcode, qd=DNSQR(qname=name, qtype=qtype), an=an)
        self.add(t + timedelta(milliseconds=self.rng.uniform(0.4, 45)), RESOLVER, host, 53, sport, reply)

    def pcapng(self) -> bytes:
        # scapy's pcapng writer only takes a path, not a file object.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / CAPTURE
            w = PcapNgWriter(str(path))
            for us, _, p in sorted(self.items, key=lambda x: (x[0], x[1])):
                p.time = us / 1_000_000
                w.write(p)
            w.close()
            return path.read_bytes()


def customers_csv(flags: Flags, rng: random.Random) -> bytes:
    rows = ["customer_id,first_name,last_name,email,phone,zip,loyalty_points,member_since,notes"]
    flag_row = rng.randint(int(N_CUSTOMERS * 0.45), int(N_CUSTOMERS * 0.8))
    for i in range(N_CUSTOMERS):
        first, last = rng.choice(_FIRST), rng.choice(_LAST)
        email = f"{first.lower()}.{last.lower()}{rng.randint(1, 99)}@{rng.choice(_MAIL)}"
        phone = f"{rng.choice(['215', '267', '610', '484'])}-555-01{rng.randint(0, 99):02d}"
        since = datetime(2019, 1, 1) + timedelta(days=rng.randint(0, 2400))
        note = f"promo override {flags.leak}" if i == flag_row else rng.choice(_NOTES)
        rows.append(f"C{10001 + i},{first},{last},{email},{phone},191{rng.randint(2, 54):02d},"
                    f"{rng.randint(0, 4800)},{since:%Y-%m-%d},{note}")
    return ("\n".join(rows) + "\n").encode()


def _chunks(data: bytes, rng: random.Random) -> list[str]:
    """Base32 (lowercase, unpadded) cut at lengths that are never a multiple of 8,
    so no chunk decodes on its own."""
    text = base64.b32encode(data).decode().rstrip("=").lower()
    out, i = [], 0
    while i < len(text):
        n = rng.choice([n for n in range(41, 59) if n % 8])
        out.append(text[i:i + n])
        i += n
    return out


def _xor(data: bytes, key: str) -> bytes:
    k = key.encode()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data))


def _exfil(cap: _Cap, rng: random.Random, chunks: list[str], base: int) -> None:
    order = sorted(range(len(chunks)), key=lambda i: i + rng.uniform(0, 9))
    resend = set(rng.sample(range(len(chunks)), round(len(chunks) * RETRANSMIT_SHARE)))
    t = EXFIL_AT
    for i in order:
        t += timedelta(seconds=rng.uniform(0.25, 1.4))
        cap.exchange(t, VICTIM_SRC, base + i, f"{chunks[i]}.{EXFIL_DOMAIN}",
                     answer=ATTACKER_IP, ttl=1, retries=1 if i in resend else 0)


def _decoy(cap: _Cap, rng: random.Random, chunks: list[str], base: int) -> None:
    t = START + timedelta(seconds=rng.uniform(5, 40))
    seq = 0
    while seq < len(chunks):
        for _ in range(rng.randint(3, 6)):
            if seq == len(chunks):
                break
            t += timedelta(milliseconds=rng.uniform(80, 400))
            cap.exchange(t, VICTIM_SRC, base + seq, f"{chunks[seq]}.{DECOY_ZONE}",
                         answer=f"198.51.100.{rng.randint(10, 20)}", ttl=60,
                         retries=1 if rng.random() < 0.05 else 0)
            seq += 1
        t += timedelta(seconds=rng.uniform(50, 75))


def _background(cap: _Cap, rng: random.Random) -> None:
    hosts = [f"10.20.{1 + i % 7}.{20 + (i * 37) % 200}" for i in range(len(STAFF))] + [VICTIM_SRC]
    internal = {f"{h}.{DOMAIN}": f"10.20.1.{10 + i}" for i, h in enumerate(_INTERNAL)}
    external = {d: f"{rng.choice(['198.51.100', '203.0.113', '192.0.2'])}.{rng.randint(2, 250)}"
                for d in _EXTERNAL}
    names = list(internal) * 3 + list(external) * 2
    for _ in range(N_BACKGROUND):
        t = START + timedelta(seconds=rng.uniform(0, SPAN))
        host = rng.choice(hosts)
        txid = rng.randint(0, 0xFFFF)
        roll = rng.random()
        retries = 1 if rng.random() < 0.02 else 0
        if roll < 0.04:
            cap.exchange(t, host, txid, rng.choice(_TYPO), rcode=3, retries=retries)
        elif roll < 0.10:
            digest = "".join(rng.choice("0123456789abcdef") for _ in range(40))
            cap.exchange(t, host, txid, f"{digest}.avqs.secvendor.example", rcode=3)
        elif roll < 0.25:
            cap.exchange(t, host, txid, rng.choice(names), qtype="AAAA", retries=retries)
        else:
            name = rng.choice(names)
            ip = internal.get(name) or external[name]
            cap.exchange(t, host, txid, name, answer=ip, ttl=300 if name in internal else 60,
                         retries=retries)


def _decode(labels: list[str], key: str) -> bytes:
    text = "".join(labels).upper()
    try:
        return _xor(base64.b32decode(text + "=" * (-len(text) % 8)), key)
    except ValueError:
        return b""


MAX_SEEDS = 25


class Shortcut(ValueError):
    """This seed lets a player skip a step with these flags; another seed will not."""


def _check(cap: _Cap, flags: Flags) -> None:
    """Fail the build unless every step of the player path is needed with these
    flags: transaction-id order, retransmit dedup, and the zone filter."""
    key, flag = payload_label(flags), flags.leak.encode()
    qs = sorted(cap.queries)
    exfil = [(txid, name.split(".")[0]) for _, _, txid, name in qs
             if name.endswith("." + EXFIL_DOMAIN)]

    def by_id(rows: list[tuple[int, str]]) -> list[str]:
        first: dict[int, str] = {}
        for txid, label in rows:
            first.setdefault(txid, label)
        return [first[i] for i in sorted(first)]

    if flag not in _decode(by_id(exfil), key):
        raise ValueError("leak: exfil stream does not decode to the flag")
    seen: set[int] = set()
    arrival = [lab for txid, lab in exfil if not (txid in seen or seen.add(txid))]
    mixed = sorted({(txid, name) for _, _, txid, name in qs
                    if name.endswith("." + EXFIL_DOMAIN) or name.endswith("." + DECOY_ZONE)})
    shortcuts = {
        "arrival order": _decode(arrival, key),
        "no retransmit dedup": _decode([lab for _, lab in sorted(exfil)], key),
        "no zone filter": _decode([name.split(".")[0] for _, name in mixed], key),
    }
    for what, plain in shortcuts.items():
        if flag in plain:
            raise Shortcut(f"leak: the flag survives decoding with {what}")


def capture(flags: Flags, seed: int = SEED) -> bytes:
    rng = random.Random(seed)
    cap = _Cap(rng)
    real = _chunks(_xor(customers_csv(flags, rng), payload_label(flags)), rng)
    decoy = _chunks(rng.randbytes(9000), rng)
    base = rng.randint(0x1000, 0x8000)
    _exfil(cap, rng, real, base)
    _decoy(cap, rng, decoy, base + rng.randint(150, 300))
    _background(cap, rng)
    _check(cap, flags)
    return cap.pcapng()


def _first_good_capture(flags: Flags, seed: int) -> bytes:
    """The capture for `seed`, or for the next seed that closes every shortcut."""
    for attempt in range(MAX_SEEDS):
        try:
            return capture(flags, seed + attempt)
        except Shortcut as exc:
            last = exc
    raise ValueError(f"{last}, for {MAX_SEEDS} seeds in a row; choose another FLAG_LEAK")


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / ARCHIVE
    write_zipcrypto(path, [(CAPTURE, _first_good_capture(flags, seed), False)], flags.patient_zero,
                    f"leak-{seed}", ZIP_TIME)
    return [path]
