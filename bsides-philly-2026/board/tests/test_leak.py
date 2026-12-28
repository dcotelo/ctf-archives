import dataclasses
import base64
import binascii
import re
import zipfile
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from scapy.layers.dns import DNS
from scapy.utils import rdpcap

from challenges.leak import gen
from challenges.patient_zero.facts import payload_label
from lib.canon import EXFIL_DOMAIN
from lib.config import load_flags
from lib.testing import (MAX_FILE, assert_deterministic, assert_not_plain, assert_size_ok,
                         build_and_solve)

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")
KEY = payload_label(FLAGS)
ET = ZoneInfo("America/New_York")
B32_LABEL = re.compile(r"[a-z2-7]{20,63}")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("leak")
    files, answer = build_and_solve("leak", tmp, FLAGS)
    assert [f.name for f in files] == ["leak.zip"]
    with zipfile.ZipFile(files[0]) as zf:
        assert [i.filename for i in zf.infolist()] == ["leak.pcapng"]
        cap = zf.read("leak.pcapng", pwd=FLAGS.patient_zero.encode())
    path = tmp / "leak.pcapng"
    path.write_bytes(cap)
    pkts = rdpcap(str(path))
    dns = []
    for p in pkts:
        if DNS in p:
            d = p[DNS]
            name = d.qd[0].qname.decode().rstrip(".") if d.qd else ""
            dns.append({"t": float(p.time), "id": d.id, "name": name, "qr": d.qr})
    return {"files": files, "answer": answer, "cap": cap, "path": path, "pkts": pkts,
            "dns": dns}


def _queries(built, zone):
    return [q for q in built["dns"] if q["qr"] == 0 and q["name"].endswith("." + zone)]


def _b32(labels):
    s = "".join(labels).upper()
    s += "=" * (-len(s) % 8)
    try:
        return base64.b32decode(s)
    except binascii.Error:
        return b""


def _xor(data, key):
    k = key.encode()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data))


def _ordered(qs):
    """The player path: dedup retransmits by transaction id, then sort by it."""
    first = {}
    for q in qs:
        first.setdefault(q["id"], q["name"].split(".")[0])
    return [first[i] for i in sorted(first)]


def _decoy_zones(built):
    zones = {}
    for q in built["dns"]:
        head, _, zone = q["name"].partition(".")
        if q["qr"] == 0 and B32_LABEL.fullmatch(head):
            zones.setdefault(zone, set()).add(q["id"])
    return {z: ids for z, ids in zones.items() if z != EXFIL_DOMAIN and len(ids) >= 50}


def test_leak_solves(built):
    assert built["answer"] == FLAGS.leak


def test_leak_decodes_to_customers_csv(built):
    plain = _xor(_b32(_ordered(_queries(built, EXFIL_DOMAIN))), KEY).decode()
    rows = plain.splitlines()
    assert rows[0].startswith("customer_id,")
    assert 200 <= len(rows) <= 600
    hits = [r for r in rows if FLAGS.leak in r]
    assert len(hits) == 1
    # Deep enough that a retransmit, a reorder and a decoy id all land before it.
    assert plain.index(FLAGS.leak) > len(plain) // 4


def test_leak_zip_needs_step1(built):
    with zipfile.ZipFile(built["files"][0]) as zf:
        info = zf.getinfo("leak.pcapng")
        assert info.flag_bits & 1
        assert info.compress_type == zipfile.ZIP_DEFLATED
        for pwd in (b"", FLAGS.body("patient_zero").encode(), FLAGS.leak.encode(),
                    FLAGS.patient_zero.upper().encode(), b"infected"):
            with pytest.raises(RuntimeError):
                zf.read(info, pwd=pwd)
        assert zf.read(info, pwd=FLAGS.patient_zero.encode()) == built["cap"]


def test_leak_noise(built):
    assert len(built["dns"]) >= 5000
    assert len(built["dns"]) == len(built["pkts"])
    exfil = _queries(built, EXFIL_DOMAIN)
    ids = [q["id"] for q in exfil]
    distinct = set(ids)
    assert ids != sorted(ids), "exfil queries must arrive out of order"
    assert (len(ids) - len(distinct)) / len(distinct) >= 0.10, "need >= 10% retransmits"
    for q in exfil:  # a retransmit repeats id and name exactly
        assert B32_LABEL.fullmatch(q["name"].split(".")[0])
    by_id = {}
    for q in exfil:
        assert by_id.setdefault(q["id"], q["name"]) == q["name"]
    decoys = _decoy_zones(built)
    assert decoys, "need at least one decoy exfil-looking stream to another zone"
    lo, hi = min(distinct), max(distinct)
    assert any(any(lo < i < hi for i in d) for d in decoys.values()), \
        "decoy transaction ids must overlap the real ones"


def test_leak_each_step_is_needed(built):
    exfil = _queries(built, EXFIL_DOMAIN)
    assert FLAGS.leak.encode() in _xor(_b32(_ordered(exfil)), KEY)
    # Packet order (dedup'd) instead of transaction-id order.
    seen, packet_order = set(), []
    for q in exfil:
        if q["id"] not in seen:
            seen.add(q["id"])
            packet_order.append(q["name"].split(".")[0])
    assert FLAGS.leak.encode() not in _xor(_b32(packet_order), KEY)
    # Transaction-id order without dropping retransmits.
    no_dedup = [q["name"].split(".")[0] for q in sorted(exfil, key=lambda q: q["id"])]
    assert FLAGS.leak.encode() not in _xor(_b32(no_dedup), KEY)
    # Every exfil-looking query, not filtered by zone.
    mixed = [q for q in built["dns"] if q["qr"] == 0
             and B32_LABEL.fullmatch(q["name"].split(".")[0])]
    merged = {}
    for q in mixed:
        merged.setdefault((q["id"], q["name"]), q)
    labels = [k[1].split(".")[0] for k in sorted(merged)]
    assert FLAGS.leak.encode() not in _xor(_b32(labels), KEY)


def test_leak_key_from_step1(built):
    data = _b32(_ordered(_queries(built, EXFIL_DOMAIN)))
    victim, label, relay = FLAGS.body("patient_zero").split("_")
    others = [victim, relay, label[:-1], label + "x", label[::-1], label.upper(),
              "invoice", "dropper", "badpretzel", "cdnsync", "pretzel", "key", "a"]
    for other in others:
        assert other != KEY
        assert FLAGS.leak.encode() not in _xor(data, other), other
    assert FLAGS.leak.encode() not in data
    for zone in _decoy_zones(built):
        assert FLAGS.leak.encode() not in _xor(_b32(_ordered(_queries(built, zone))), KEY)


def test_leak_not_plain(built):
    body = FLAGS.body("leak")
    assert_not_plain(built["files"], body)
    assert body.encode() not in built["cap"]
    labels = [q["name"].split(".")[0] for q in built["dns"] if q["qr"] == 0
              and B32_LABEL.fullmatch(q["name"].split(".")[0])]
    exfil = _ordered(_queries(built, EXFIL_DOMAIN))
    for seq in (labels, exfil):
        joined = "".join(seq)
        assert body.encode() not in _b32(seq)
        for s in (joined, joined + "=" * (-len(joined) % 4)):
            for dec in (base64.b64decode, base64.urlsafe_b64decode):
                try:
                    out = dec(s)
                except (binascii.Error, ValueError):
                    continue
                assert body.encode() not in out


def test_leak_timeline(built):
    times = [float(p.time) for p in built["pkts"]]
    assert times == sorted(times)
    start = datetime.fromtimestamp(times[0], ET)
    end = datetime.fromtimestamp(times[-1], ET)
    assert start.date() == end.date() == datetime(2026, 12, 10).date()
    assert start.weekday() == 3  # Thursday
    assert 18 <= start.hour and end.hour <= 22


def test_leak_size(built):
    assert_size_ok(built["files"])
    limit = MAX_FILE * 0.85
    assert built["files"][0].stat().st_size <= limit
    assert len(built["cap"]) <= limit


def test_leak_deterministic(tmp_path):
    assert_deterministic("leak", tmp_path, FLAGS)


def test_build_moves_to_the_next_seed_when_flags_open_a_shortcut(tmp_path):
    flags = dataclasses.replace(FLAGS, patient_zero="bsides{tnguyen_rwcsbt_mta7}",
                                leak="bsides{81u33xtplpf_t75v2seh60kvj50}")
    with pytest.raises(gen.Shortcut):
        gen.capture(flags, gen.SEED)
    _, answer = build_and_solve("leak", tmp_path, flags)
    assert answer == flags.leak


def test_build_gives_up_with_advice(tmp_path, monkeypatch):
    def always(flags, seed):
        raise gen.Shortcut("leak: no good")
    monkeypatch.setattr(gen, "capture", always)
    with pytest.raises(ValueError, match="choose another FLAG_LEAK"):
        gen.build(FLAGS, tmp_path)
