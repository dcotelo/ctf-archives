import re

from lib.canon import COMPANY
from lib.config import load_flags
from lib.testing import (assert_deterministic, assert_not_plain, assert_size_ok,
                         build_and_solve)

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")


def test_receipt_solves(tmp_path):
    files, answer = build_and_solve("receipt", tmp_path, FLAGS)
    assert [f.name for f in files] == ["print.bin"]
    assert answer == FLAGS.receipt


def test_receipt_not_plain(tmp_path):
    files, _ = build_and_solve("receipt", tmp_path, FLAGS)
    assert_not_plain(files, FLAGS.body("receipt"))
    assert_size_ok(files)
    assert files[0].stat().st_size <= 0.85 * 5 * 1024 * 1024


def test_receipt_has_decoys(tmp_path):
    files, _ = build_and_solve("receipt", tmp_path, FLAGS)
    data = files[0].read_bytes()
    cuts = data.count(b"\x1dV")
    assert cuts >= 20
    assert data.count(COMPANY.encode()) >= 20
    assert data.count(b"\x1b@") >= 20


def test_receipt_decoys_also_styled(tmp_path):
    """Per-character styling is not unique to the ransom note."""
    from challenges.receipt.solve import render_all
    files, _ = build_and_solve("receipt", tmp_path, FLAGS)
    data = files[0].read_bytes()
    # many receipts carry a styled pickup tag, so style density alone gives nothing away
    assert data.count(b"\x1bE\x01") > 200
    texts = render_all(data)
    assert sum(1 for t in texts if FLAGS.prefix + "{" in t.replace("\n", "")) == 1
    assert sum(1 for t in texts if "PICKUP TAG" in t) >= 20


def test_receipt_deterministic(tmp_path):
    assert_deterministic("receipt", tmp_path, FLAGS)
