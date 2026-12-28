import email
import io
import re
import zipfile

import pytest

from lib.canon import VICTIM_USER
from lib.config import load_flags
from lib.testing import assert_deterministic, assert_not_plain, assert_size_ok, build_and_solve

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")
VICTIM, LABEL, RELAY = FLAGS.body("patient_zero").split("_")


def _members(files):
    assert [f.name for f in files] == ["phish.zip"]
    with zipfile.ZipFile(files[0]) as zf:
        return {i.filename: zf.read(i) for i in zf.infolist()}


def test_pz_solves(tmp_path):
    _, answer = build_and_solve("patient_zero", tmp_path, FLAGS)
    assert answer == FLAGS.patient_zero


def test_pz_body_shape(tmp_path):
    from pathlib import Path
    text = (Path(__file__).parent.parent / "event.env.example").read_text()
    good = FLAGS.patient_zero
    for bad in ("bsides{tnguyen_invoicedrop}", "bsides{tnguyen_invoice_drop_mailrelay9}",
                "bsides{tnguyen__mailrelay9}", "bsides{tnguyen_invoicedrop_mail-relay9}",
                "bsides{dkhan_invoicedrop_mailrelay9}"):
        p = tmp_path / "event.env"
        p.write_text(text.replace(good, bad))
        with pytest.raises(ValueError, match="FLAG_PATIENT_ZERO"):
            load_flags(p)


def test_pz_victim_is_canon():
    assert VICTIM == VICTIM_USER


def test_pz_lookalikes(tmp_path):
    files, _ = build_and_solve("patient_zero", tmp_path, FLAGS)
    m = _members(files)
    emls = {n: b for n, b in m.items() if n.startswith("mail/") and n.endswith(".eml")}
    assert len(emls) >= 15
    maillog = m["maillog"].decode()
    proxy = m["proxy.log"].decode()
    hits = []
    for name, raw in emls.items():
        mid = email.message_from_bytes(raw)["Message-ID"].strip("<>")
        local = mid.split("@")[0]
        qids = re.findall(r"(\w+): message-id=<" + re.escape(mid) + ">", maillog)
        assert len(qids) == 1
        delivered = f"{qids[0]}: to=<" in maillog and re.search(
            re.escape(qids[0]) + r": to=.*status=sent", maillog) is not None
        clicked = f"m={local} " in proxy
        if delivered and clicked:
            hits.append(name)
    assert len(hits) == 1


def test_pz_facts_split(tmp_path):
    files, _ = build_and_solve("patient_zero", tmp_path, FLAGS)
    m = _members(files)
    where = lambda tok: sorted(n for n, b in m.items() if tok.encode() in b)  # noqa: E731
    assert where(VICTIM) == ["maillog", "proxy.log"]
    (label_file,) = where(LABEL)
    (relay_file,) = where(RELAY)
    assert label_file == relay_file and label_file.endswith(".eml")
    msg = email.message_from_bytes(m[label_file])
    assert re.search(r"https://" + LABEL + r"\.", msg.get_payload())
    received = "\n".join(msg.get_all("Received"))
    assert RELAY in received and LABEL not in received


def test_pz_not_plain(tmp_path):
    files, _ = build_and_solve("patient_zero", tmp_path, FLAGS)
    assert_not_plain(files, FLAGS.body("patient_zero"))


def test_pz_size_and_volume(tmp_path):
    files, _ = build_and_solve("patient_zero", tmp_path, FLAGS)
    assert_size_ok(files)
    m = _members(files)
    assert m["maillog"].count(b"\n") >= 3000
    assert m["proxy.log"].count(b"\n") >= 3000


def test_pz_deterministic(tmp_path):
    assert_deterministic("patient_zero", tmp_path, FLAGS)
