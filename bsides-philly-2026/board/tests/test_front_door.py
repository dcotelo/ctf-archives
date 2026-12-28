import gzip
import re

from lib.canon import ATTACKER_IP, VICTIM_USER
from lib.config import load_flags
from lib.testing import assert_deterministic, assert_size_ok, build_and_solve

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")


def _lines(files):
    assert [f.name for f in files] == ["auth.log.gz"]
    return gzip.decompress(files[0].read_bytes()).decode().splitlines()


def test_front_door_solves(tmp_path):
    _, answer = build_and_solve("front_door", tmp_path, FLAGS)
    assert answer == FLAGS.front_door


def test_front_door_size(tmp_path):
    files, _ = build_and_solve("front_door", tmp_path, FLAGS)
    assert len(files) == 1 and files[0].name == "auth.log.gz"
    assert len(_lines(files)) >= 200_000
    assert_size_ok(files)


def test_front_door_one_success_from_attacker(tmp_path):
    files, _ = build_and_solve("front_door", tmp_path, FLAGS)
    lines = _lines(files)
    ok = [l for l in lines if "Accepted" in l and f"from {ATTACKER_IP} " in l]
    bad = [l for l in lines if "Failed" in l and f"from {ATTACKER_IP} " in l]
    assert len(ok) == 1 and f"for {VICTIM_USER} " in ok[0]
    assert len(bad) >= 500


def test_front_door_decoy_sessions(tmp_path):
    files, _ = build_and_solve("front_door", tmp_path, FLAGS)
    body = FLAGS.body("front_door")
    shape = re.compile(r"session=([0-9a-f]{24})$")
    sessions = set()
    for l in _lines(files):
        m = shape.search(l)
        assert m, l
        sessions.add(m.group(1))
    assert len(sessions) > 1000
    assert body in sessions


def test_front_door_deterministic(tmp_path):
    assert_deterministic("front_door", tmp_path, FLAGS)


def test_front_door_size_margin(tmp_path):
    files, _ = build_and_solve("front_door", tmp_path, FLAGS)
    assert files[0].stat().st_size <= 0.85 * 5 * 1024 * 1024
