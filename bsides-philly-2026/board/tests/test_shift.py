import zipfile
import openpyxl

from lib.canon import STAFF, VICTIM_USER
from lib.config import load_flags
from lib.testing import assert_deterministic, assert_size_ok, build_and_solve

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")


def test_shift_solves(tmp_path):
    files, answer = build_and_solve("shift", tmp_path, FLAGS)
    assert [f.name for f in files] == ["schedule.xlsx"]
    assert answer == FLAGS.shift
    assert_size_ok(files)


def test_shift_sheet_very_hidden(tmp_path):
    files, _ = build_and_solve("shift", tmp_path, FLAGS)
    wb = openpyxl.load_workbook(files[0])
    states = {ws.title: ws.sheet_state for ws in wb.worksheets}
    assert states["notes"] == "veryHidden"
    visible = [t for t, s in states.items() if s == "visible"]
    assert visible and all(states[t] != "veryHidden" for t in visible)
    for t in visible:
        for row in wb[t].iter_rows(values_only=True):
            assert not any(FLAGS.body("shift") in str(c) for c in row if c is not None)


def test_shift_victim_on_shift(tmp_path):
    files, _ = build_and_solve("shift", tmp_path, FLAGS)
    wb = openpyxl.load_workbook(files[0])
    rows = [r for r in wb["Week"].iter_rows(min_row=2, values_only=True) if r[0] == "Thu"]
    victim = next(p["name"] for p in STAFF if p["user"] == VICTIM_USER)
    assert any(r[1] == victim and r[3] <= "16:42" < r[4] for r in rows)


def test_shift_deterministic(tmp_path):
    assert_deterministic("shift", tmp_path, FLAGS)


def test_shift_build_time_is_not_stamped(tmp_path):
    files, _ = build_and_solve("shift", tmp_path, FLAGS)
    with zipfile.ZipFile(files[0]) as zf:
        assert b">2026-12-02T14:25:59Z</dcterms:modified>" in zf.read("docProps/core.xml")
