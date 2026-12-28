"""Delivery tracker: a 2,000-commit repo; the one valid leaked key sits in an unreachable commit."""
from __future__ import annotations

import gzip
import io
import os
import random
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from lib.canon import COMPANY, SEED, STAFF
from lib.config import Flags

from .src.keys import crc8

COMMITS = 2100
BASE_TS = 1_735_689_600 + 0  # 2025-01-01T00:00:00Z, one commit every 4 hours
UNREACH_TS = 1_766_016_000  # 2025-12-18T00:00:00Z, after main's last commit (~2025-12-16)
KEY_COMMITS = 40
UNREACHABLE_DECOYS = 3
_HEX = "0123456789abcdef"
# git adds settings of its own on some systems (ignorecase on macOS), so the
# published config is written out in full: every system must build the same file.
_CONFIG = """[core]
\trepositoryformatversion = 0
\tfilemode = true
\tbare = false
\tlogallrefupdates = true
\tignorecase = true
\tprecomposeunicode = true
\tautocrlf = false
[gc]
\tauto = 0
[commit]
\tgpgsign = false
"""
_KEYS_SRC = Path(__file__).with_name("src") / "keys.py"
_ROUTES = ["Fishtown", "Manayunk", "Roxborough", "Port Richmond", "Kensington", "Bella Vista",
           "Germantown", "Queen Village", "Chestnut Hill", "South Philly", "Frankford", "Overbrook"]
_VERBS = ["update", "fix", "add", "tweak", "correct", "refresh", "backfill"]
_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent",
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C", "TZ": "UTC"}
_IDENT = {"GIT_AUTHOR_NAME": "Jerome Whitfield", "GIT_AUTHOR_EMAIL": f"jwhitfield@pretzelworks.example",
          "GIT_COMMITTER_NAME": "Jerome Whitfield", "GIT_COMMITTER_EMAIL": "jwhitfield@pretzelworks.example"}

README = f"""# {COMPANY} delivery tracker

Route manifests and gateway configuration for the delivery vans.
Manifests live in manifests/, one file per dispatch run.
"""


def _git(repo: Path, *args: str, stdin: bytes | None = None, extra: dict | None = None) -> bytes:
    env = {**_ENV, **(extra or {})}
    return subprocess.run(["git", "-C", str(repo), *args], env=env, input=stdin,
                          check=True, capture_output=True).stdout


def _key(rng: random.Random, valid: bool) -> str:
    head = "".join(rng.choice(_HEX) for _ in range(30))
    good = crc8(head)
    tail = good if valid else (good + rng.randint(1, 255)) & 0xFF
    return f"spw_live_{head}{tail:02x}"


def _body(rng: random.Random) -> str:
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789_") for _ in range(16))


def _stream(rng: random.Random, prefix: str) -> tuple[bytes, list[tuple[int, str]]]:
    """fast-import stream for COMMITS commits on main; returns it plus (index, key) decoy list."""
    out = io.BytesIO()

    def data(b: bytes) -> None:
        out.write(b"data %d\n" % len(b) + b + b"\n")

    key_at = set(rng.sample(range(5, COMMITS - 5), KEY_COMMITS))
    decoys: list[tuple[int, str]] = []
    for n in range(COMMITS):
        who = STAFF[rng.randrange(len(STAFF))]
        ts = BASE_TS + n * 14400
        ident = f"{who['name']} <{who['user']}@pretzelworks.example> {ts} +0000"
        files: list[tuple[str, bytes]] = []
        if n == 0:
            msg = "initial import of the delivery tracker"
            files += [("README.md", README.encode()), ("src/keys.py", _KEYS_SRC.read_bytes()),
                      ("config/gateway.env", b"GATEWAY_URL=https://gw.pretzelworks.example\nGATEWAY_KEY=\n")]
        else:
            route = rng.choice(_ROUTES)
            msg = f"{rng.choice(_VERBS)} {route} manifest for run {n}"
        rows = "".join(f"{rng.randint(1000, 9999)},{rng.choice(_ROUTES)},{rng.randint(1, 40)} trays\n"
                       for _ in range(rng.randint(2, 5)))
        files.append((f"manifests/run-{n:04d}.csv", ("order,route,load\n" + rows).encode()))
        if n in key_at:
            k = _key(rng, False)
            decoys.append((n, k))
            body = f"GATEWAY_URL=https://gw.pretzelworks.example\nGATEWAY_KEY={k}\n".encode()
            files.append(("config/gateway.env", body))
            if len(decoys) % 3 == 0:
                msg = f"rotate leaked key {k}"
            else:
                msg = f"rotate gateway key (run {n})"
        out.write(b"commit refs/heads/main\n")
        out.write(f"author {ident}\ncommitter {ident}\n".encode())
        data(msg.encode())
        for path, content in files:
            out.write(f"M 100644 inline {path}\n".encode())
            data(content)
        out.write(b"\n")
    return out.getvalue(), decoys


def _tar(root: Path, dest: Path) -> None:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tf:
        def add(path: Path, arc: str) -> None:
            info = tarfile.TarInfo(arc)
            info.mtime, info.uid, info.gid, info.uname, info.gname = 1_735_689_600, 0, 0, "", ""
            if path.is_dir():
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tf.addfile(info)
                for child in sorted(os.listdir(path)):
                    c = path / child
                    skip = {".git/index", ".git/ORIG_HEAD", ".git/branches"}
                    rel = c.relative_to(root).as_posix()
                    if rel in skip or rel.startswith(".git/logs") or rel.startswith(".git/hooks"):
                        continue
                    add(c, f"tracker/{rel}")
            else:
                data = path.read_bytes()
                info.size, info.mode = len(data), 0o644
                tf.addfile(info, io.BytesIO(data))
        add(root, "tracker")
    with dest.open("wb") as fh:
        with gzip.GzipFile(filename="", fileobj=fh, mode="wb", compresslevel=9, mtime=0) as gz:
            gz.write(raw.getvalue())


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    rng = random.Random(seed)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "core.autocrlf", "false")
        _git(repo, "config", "gc.auto", "0")
        _git(repo, "config", "commit.gpgsign", "false")
        stream, _ = _stream(rng, flags.prefix)
        _git(repo, "fast-import", "--quiet", stdin=stream)
        _git(repo, "checkout", "-q", "-f", "main")

        # Unreachable commits: written loose (commit-tree/write-tree), no ref, no reflog entry.
        revs = _git(repo, "rev-list", "main").decode().split()
        stamp = {**_IDENT, "GIT_AUTHOR_DATE": f"{UNREACH_TS} +0000", "GIT_COMMITTER_DATE": f"{UNREACH_TS} +0000"}
        real = _key(rng, True)
        entries = [(real, f"rotate leaked key {real}; flag {flags.tracker}")]
        for _ in range(UNREACHABLE_DECOYS):
            k = _key(rng, False)
            entries.append((k, f"rotate leaked key {k}; flag {flags.prefix}{{{_body(rng)}}}"))
        rng.shuffle(entries)
        for i, (k, msg) in enumerate(entries):
            parent = revs[rng.randrange(200, len(revs) - 200)]
            blob = _git(repo, "hash-object", "-w", "--stdin",
                        stdin=f"GATEWAY_URL=https://gw.pretzelworks.example\nGATEWAY_KEY={k}\n".encode()).decode().strip()
            idx = str(Path(tmp) / f"idx{i}")
            ie = {"GIT_INDEX_FILE": idx}
            _git(repo, "read-tree", parent, extra=ie)
            _git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},config/gateway.env", extra=ie)
            tree = _git(repo, "write-tree", extra=ie).decode().strip()
            _git(repo, "commit-tree", tree, "-p", parent, "-m", msg, extra={**stamp, "GIT_AUTHOR_DATE": f"{UNREACH_TS + i} +0000",
                                                                       "GIT_COMMITTER_DATE": f"{UNREACH_TS + i} +0000"})
        (repo / ".git" / "config").write_text(_CONFIG)
        path = out / "tracker.tar.gz"
        _tar(repo, path)
    return [path]
