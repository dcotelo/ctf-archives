from pathlib import Path

import pytest

from lib.config import load_flags

EXAMPLE = Path(__file__).parent.parent / "event.env.example"


def _write(tmp_path, transform=lambda t: t):
    p = tmp_path / "event.env"
    p.write_text(transform(EXAMPLE.read_text()))
    return p


def test_load_ok(tmp_path):
    flags = load_flags(_write(tmp_path))
    assert flags.prefix == "bsides"
    assert flags.front_door == "bsides{3f9a1c0be47d52a86c1e90d4}"


def test_missing_key_named(tmp_path):
    p = _write(tmp_path, lambda t: "\n".join(
        ln for ln in t.splitlines() if not ln.startswith("FLAG_LEAK=")))
    with pytest.raises(ValueError, match="FLAG_LEAK"):
        load_flags(p)


def test_uppercase_body_rejected(tmp_path):
    p = _write(tmp_path, lambda t: t.replace("dummy_key", "Dummy_Key"))
    with pytest.raises(ValueError, match="FLAG_KEY"):
        load_flags(p)


def test_prefix_mismatch_rejected(tmp_path):
    p = _write(tmp_path, lambda t: t.replace(
        "FLAG_SHIFT=bsides{", "FLAG_SHIFT=other{"))
    with pytest.raises(ValueError, match="FLAG_SHIFT"):
        load_flags(p)


def test_body_extracts(tmp_path):
    flags = load_flags(_write(tmp_path))
    assert flags.body("patient_zero") == "tnguyen_invoicedrop_mailrelay9"
    assert flags.body("backup") == "dummy_backup"


@pytest.mark.parametrize("bad", ["3f9a1c0be47d52a86c1e90d", "3f9a1c0be47d52a86c1e90d4a", "3F9A1C0BE47D52A86C1E90D4", "3f9a1c0be47d52a86c1e90dg"])
def test_front_door_body_must_be_24_hex(tmp_path, bad):
    p = _write(tmp_path, lambda t: t.replace("3f9a1c0be47d52a86c1e90d4", bad))
    with pytest.raises(ValueError, match="FLAG_FRONT_DOOR"):
        load_flags(p)


@pytest.mark.parametrize("bad", ["dummy_tracker", "dummy_tracker_012", "dummy_tracker_0", "DUMMY_TRACKER_01"])
def test_tracker_body_must_be_16_chars(tmp_path, bad):
    p = _write(tmp_path, lambda t: t.replace("dummy_tracker_01", bad))
    with pytest.raises(ValueError, match="FLAG_TRACKER"):
        load_flags(p)


def test_tracker_body_16_chars_ok(tmp_path):
    flags = load_flags(_write(tmp_path))
    assert flags.body("tracker") == "dummy_tracker_01"


def test_receipt_flag_over_42_chars_rejected(tmp_path):
    p = _write(tmp_path, lambda t: t.replace(
        "FLAG_RECEIPT=bsides{dummy_receipt}", "FLAG_RECEIPT=bsides{" + "a" * 40 + "}"))
    with pytest.raises(ValueError, match="FLAG_RECEIPT"):
        load_flags(p)


def test_receipt_flag_42_chars_ok(tmp_path):
    body = "a" * (42 - len("bsides{}"))
    p = _write(tmp_path, lambda t: t.replace(
        "FLAG_RECEIPT=bsides{dummy_receipt}", f"FLAG_RECEIPT=bsides{{{body}}}"))
    flags = load_flags(p)
    assert len(flags.receipt) == 42
