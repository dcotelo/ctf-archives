import os
import re
import subprocess
import tarfile

import pytest

from challenges.tracker.gen import _CONFIG
from challenges.tracker.src.keys import is_valid_key
from lib.config import load_flags
from lib.testing import assert_deterministic, assert_not_plain, assert_size_ok, build_and_solve

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")
KEY = re.compile(r"spw_live_[0-9a-f]{32}")
_GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "PATH": os.environ["PATH"],
            "HOME": "/nonexistent"}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tracker")
    files, answer = build_and_solve("tracker", tmp, FLAGS)
    repo = tmp / "x"
    repo.mkdir()
    with tarfile.open(files[0]) as tf:
        tf.extractall(repo, filter="data")
    return files, answer, repo / "tracker"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], env=_GIT_ENV, check=True,
                          capture_output=True, text=True).stdout


def test_tracker_solves(built):
    files, answer, _ = built
    assert [f.name for f in files] == ["tracker.tar.gz"]
    assert answer == FLAGS.tracker
    assert_size_ok(files)


def test_tracker_history_size(built):
    files, _, repo = built
    assert int(git(repo, "rev-list", "--count", "main").strip()) >= 2000
    assert files[0].stat().st_size <= 5 * 1024 * 1024


def test_tracker_decoys(built):
    _, _, repo = built
    keys = set(KEY.findall(git(repo, "log", "-p", "main")))
    assert len(keys) >= 30
    assert not [k for k in keys if is_valid_key(k)]


def test_tracker_real_key_unreachable(built):
    _, _, repo = built
    body = FLAGS.body("tracker")
    reachable = git(repo, "log", "--all", "-p")
    assert body not in reachable
    assert not [k for k in KEY.findall(reachable) if is_valid_key(k)]
    unreachable = [l.split()[-1] for l in git(repo, "fsck", "--unreachable", "--no-reflogs", "--no-progress").splitlines()
                   if l.startswith("unreachable commit")]
    assert unreachable
    msgs = [git(repo, "cat-file", "-p", sha) for sha in unreachable]
    hits = [m for m in msgs if body in m]
    assert len(hits) == 1
    valid = [k for m in msgs for k in KEY.findall(m) if is_valid_key(k)]
    assert len(valid) == 1 and valid[0] in hits[0]
    assert len(unreachable) > 1  # invalid-key decoys are unreachable too
    # loose, not packed
    for sha in unreachable:
        assert os.path.exists(repo / ".git" / "objects" / sha[:2] / sha[2:])


def test_tracker_not_plain(built):
    files, _, repo = built
    assert_not_plain(files, FLAGS.body("tracker"))
    assert FLAGS.body("tracker").encode() not in files[0].read_bytes()
    for p in (repo / ".git" / "objects" / "pack").glob("*.pack"):
        assert FLAGS.body("tracker").encode() not in p.read_bytes()


def test_tracker_deterministic(tmp_path):
    assert_deterministic("tracker", tmp_path, FLAGS)


def test_tracker_same_on_every_system(built):
    """git's own per-system extras must not reach the published file."""
    _, _, repo = built
    assert (repo / ".git" / "config").read_text() == _CONFIG
    assert not (repo / ".git" / "branches").exists()
