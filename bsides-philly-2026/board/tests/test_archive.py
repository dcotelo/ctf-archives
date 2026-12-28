"""The importable event archives: shape, totals, stories, files, and flag swapping."""
import base64
import hashlib
import json
import re

import pytest

from lib import archive, dist
from lib.config import load_flags

FLAGS = load_flags(archive.BOARD / "event.env.example")
PI_EXAMPLE = archive.PI_HUB / "event.env.example"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return dist.build_all(FLAGS, tmp_path_factory.mktemp("dist"))


@pytest.fixture(scope="module")
def online(built):
    return archive.make_bundle(FLAGS, built)


@pytest.fixture(scope="module")
def full(built):
    return archive.make_bundle(FLAGS, built, archive.load_pi(PI_EXAMPLE))


def test_totals(online, full):
    for bundle, count, points in ((online, 9, 1800), (full, 13, 2700)):
        cs = bundle["classic"]["challenges"]
        assert len(cs) == count and sum(c["points"] for c in cs) == points
        assert len({c["id"] for c in cs}) == count
        assert [c["order"] for c in cs] == list(range(1, count + 1))


def test_envelope(online):
    assert online["kind"] == "archive" and online["version"] == 3
    assert online["classic"]["version"] == 2
    assert online["event"] == {"name": "BSides Philly 2026 CTF", "timeZone": "America/New_York"}
    assert online["settings"] == {"hintsEnabled": True, "hintCost": 30, "hintsMinSolves": 0,
                                  "enabledModuleIds": ["classic"]}


def test_every_challenge_is_playable(full):
    cats = full["classic"]["categories"]
    for c in full["classic"]["challenges"]:
        assert c["caseSensitive"] is True and c["category"] in cats
        assert c["description"] and c["hint"] and re.fullmatch(r"bsides\{[^{}\s]+\}", c["flag"])
        assert "TABLE LOCATION" not in c["description"] + c["hint"]
        assert not re.search(r"^Hint \d+:", c["hint"], re.M)
        assert c["flag"] not in c["description"] + c["hint"]
        assert "releaseAt" not in c and "enabled" not in c


def test_stories(online, full):
    steps = {s["id"]: s["steps"] for s in online["classic"]["stories"]}
    assert steps == {"pretzel-works": ["pz-patient-zero", "pz-leak", "pz-key"]}
    steps = {s["id"]: s["steps"] for s in full["classic"]["stories"]}
    assert steps["back-office"] == ["os-captive", "os-backoffice"] and len(steps) == 2


def test_files_match_their_metadata(online, built):
    meta = {(c["id"], a["sha256"]): a for c in online["classic"]["challenges"]
            for a in c.get("attachments", [])}
    assert len(meta) == len(online["attachmentFiles"]) == sum(len(f) for f in built.values()) == 10
    for f in online["attachmentFiles"]:
        assert set(f) == {"item", "sha256", "bytes"}
        data = base64.b64decode(f["bytes"], validate=True)
        a = meta[(f["item"], f["sha256"])]
        assert hashlib.sha256(data).hexdigest() == f["sha256"] and len(data) == a["size"]


def test_other_prefix_ssid_and_address_reach_the_board_text(built, tmp_path):
    env = tmp_path / "pi.env"
    env.write_text(PI_EXAMPLE.read_text().replace("bsides{", "acme{").replace("=bsides", "=acme")
                   .replace("BSides-OWASP-CTF", "Acme-CTF").replace("10.42.0.1", "10.9.0.1"))
    text = json.dumps(archive.on_site(archive.load_pi(env), 1))
    assert "acme{...}" in text and "Acme-CTF" in text and "10.9.0.1" in text
    assert "bsides{" not in text and "BSides-OWASP-CTF" not in text and "10.42.0.1" not in text


def test_mixed_prefixes_are_refused(built, tmp_path):
    env = tmp_path / "pi.env"
    env.write_text(PI_EXAMPLE.read_text().replace("bsides{", "acme{").replace("=bsides", "=acme"))
    with pytest.raises(ValueError, match="FLAG_PREFIX"):
        archive.make_bundle(FLAGS, built, archive.load_pi(env))


def test_solver_mismatch_stops_the_build(built, monkeypatch):
    from challenges.shift import solve
    monkeypatch.setattr(solve, "solve", lambda files, known: "bsides{wrong}")
    with pytest.raises(ValueError, match="shift"):
        archive.check_solvers(FLAGS, {"shift": built["shift"]})


def test_write_is_repeatable_with_checksums(online, full, tmp_path):
    for name in ("a", "b"):
        archive.write_all({"online": online, "full": full}, tmp_path / name)
    a, b = tmp_path / "a", tmp_path / "b"
    assert {p.name: p.read_bytes() for p in a.iterdir()} == {p.name: p.read_bytes() for p in b.iterdir()}
    for line in (a / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((a / name).read_bytes()).hexdigest() == digest
