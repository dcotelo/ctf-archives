import re
import zipfile
from dataclasses import replace

from challenges.backup import gen
from lib.canon import LOGO_PNG, SEED
from lib.config import load_flags
from lib.testing import assert_deterministic, assert_not_plain, assert_size_ok, build_and_solve

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")


def _zip(files):
    assert [f.name for f in files] == ["backup-2026-12-09.zip", "pretzel-logo.png"]
    return zipfile.ZipFile(files[0])


def test_backup_solves(tmp_path):
    files, answer = build_and_solve("backup", tmp_path, FLAGS)
    assert answer == FLAGS.backup
    assert_size_ok(files)


def test_backup_password_strong():
    pw = gen.password(FLAGS, SEED)
    assert re.fullmatch(r"[A-Za-z0-9]{24}", pw)
    assert pw == gen.password(FLAGS, SEED)
    assert pw != gen.password(FLAGS, SEED + 1)
    other_flags = replace(FLAGS, backup=FLAGS.prefix + "{dummy_backup_other}")
    assert pw != gen.password(other_flags, SEED)


def test_backup_known_file_stored(tmp_path):
    files, _ = build_and_solve("backup", tmp_path, FLAGS)
    assert files[1].read_bytes() == LOGO_PNG
    with _zip(files) as zf:
        info = zf.getinfo("pretzel-logo.png")
        assert info.compress_type == zipfile.ZIP_STORED
        assert info.flag_bits & 1  # encrypted
        assert zf.read(info, pwd=gen.password(FLAGS, SEED).encode()) == LOGO_PNG
        flag = zf.getinfo("flag.txt")
        assert flag.compress_type == zipfile.ZIP_DEFLATED
        assert FLAGS.backup.encode() in zf.read(flag, pwd=gen.password(FLAGS, SEED).encode())


def test_backup_not_plain(tmp_path):
    files, _ = build_and_solve("backup", tmp_path, FLAGS)
    assert_not_plain(files, FLAGS.body("backup"))


def test_backup_deterministic(tmp_path):
    assert_deterministic("backup", tmp_path, FLAGS)
