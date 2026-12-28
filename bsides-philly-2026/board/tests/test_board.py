"""Board-wide checks: board text, hints, dist build, admin checklist, address helper."""
import re
from pathlib import Path

import pytest

from challenges.patient_zero import gen as pz_gen
from lib import addresses, dist
from lib.config import SLUGS, load_flags

BOARD = Path(__file__).parent.parent
CHALLENGES = BOARD / "challenges"
FLAGS = load_flags(BOARD / "event.env.example")
ENV_FILES = [p for p in (BOARD / "event.env.example", BOARD.parent / "flags.2026.env", BOARD / "event.env")
             if p.exists()]

POINTS = {"patient_zero": 200, "leak": 300, "key": 400, "front_door": 100, "loyalty": 200,
          "receipt": 100, "tracker": 200, "shift": 100, "backup": 200}
CATEGORY = {"patient_zero": "Incident: Pretzel Works", "leak": "Incident: Pretzel Works",
            "key": "Incident: Pretzel Works", "front_door": "Forensics", "receipt": "Forensics",
            "tracker": "Forensics", "shift": "Forensics", "loyalty": "Reversing", "backup": "Crypto"}
WAVE = {"patient_zero": "08:00", "front_door": "08:00", "loyalty": "08:00",
        "leak": "12:00", "receipt": "12:00", "tracker": "12:00",
        "key": "14:00", "shift": "14:00", "backup": "14:00"}
UTC = {"08:00": "13:00", "12:00": "17:00", "14:00": "19:00"}
STORY = {"patient_zero": 1, "leak": 2, "key": 3}
MAX_HINT_SHARE, MAX_TOTAL_HINT_SHARE = 0.30, 0.50


def readme(slug: str) -> str:
    return (CHALLENGES / slug / "README.md").read_text()


def section(text: str, name: str) -> str:
    m = re.search(rf"^## {re.escape(name)}\n(.*?)(?=^## |^### |\Z)", text, re.M | re.S)
    assert m, f"no '## {name}' section"
    return m.group(1)


def board_text(slug: str) -> str:
    lines = [ln[1:].lstrip() if ln.startswith(">") else None
             for ln in section(readme(slug), "Board text").splitlines()]
    return re.sub(r"\s+", " ", " ".join(ln for ln in lines if ln is not None)).strip()


def hints(slug: str) -> list[int]:
    return [int(c) for c in re.findall(r"^\d+\. \(cost (\d+)\)", section(readme(slug), "Hints"), re.M)]


def points(slug: str) -> int:
    return int(re.match(r"# .*\((\d+) points", readme(slug)).group(1))


def flag_bodies() -> set[str]:
    out = set()
    for path in ENV_FILES:
        f = load_flags(path)
        for slug in SLUGS:
            body = f.body(slug)
            out.add(body)
            if slug == "patient_zero":
                out.update(body.split("_")[1:])
    return out


@pytest.mark.parametrize("slug", SLUGS)
def test_board_text_states_flag_shape(slug):
    text = board_text(slug)
    assert "<prefix>{" in text and "bsides{...}" in text, text
    assert "laptop" in text


@pytest.mark.parametrize("slug", ["leak", "key"])
def test_chain_text_names_unzip(slug):
    assert "use `unzip` or 7-Zip; the password is your previous flag" in board_text(slug)


@pytest.mark.parametrize("slug", SLUGS)
def test_board_text_no_flag(slug):
    text = readme(slug)
    for body in flag_bodies():
        assert body not in text, f"{slug} README holds a flag body"
    assert not re.search(r"\b(bsides|ctf)\{[a-z0-9_]{4,}\}", text)


def test_patient_zero_example_relay_is_impossible():
    text = board_text("patient_zero")
    example = re.search(r"such as `([a-z0-9]+)` in `\1\.sender\.example`", text).group(1)
    pool = {f"{n}{k}" for n in pz_gen._RELAY_NAMES for k in range(1, 20)}
    assert example == "relay01" and example not in pool
    assert not re.fullmatch(RELAY_STYLE, example)


LABEL_STYLE = r"[a-z]+"
RELAY_STYLE = r"[a-z]+([1-9]|1[0-9])"


@pytest.mark.parametrize("path", ENV_FILES, ids=lambda p: p.name)
def test_patient_zero_tokens_match_decoy_style(path):
    _, label, relay = load_flags(path).body("patient_zero").split("_")
    assert re.fullmatch(LABEL_STYLE, label), label
    assert re.fullmatch(RELAY_STYLE, relay), relay
    assert label not in pz_gen._LABELS


def test_decoy_style_documented():
    for text in (readme("patient_zero"), (BOARD / "event.env.example").read_text(),
                 (BOARD / "admin-checklist.md").read_text()):
        assert "letters only" in text and "1..19" in text.replace("1 to 19", "1..19")


def test_points_total():
    assert sum(POINTS.values()) == 1800
    assert "1,800 points" in CHECKLIST.read_text()


@pytest.mark.parametrize("slug", SLUGS)
def test_every_challenge_has_hint(slug):
    costs, pts = hints(slug), points(slug)
    assert pts == POINTS[slug]
    assert len(costs) >= 1
    for c in costs:
        assert c <= MAX_HINT_SHARE * pts, f"{slug}: hint {c} over 30% of {pts}"
    assert sum(costs) <= MAX_TOTAL_HINT_SHARE * pts, f"{slug}: hints {costs} over 50% of {pts}"


@pytest.fixture(scope="module")
def example_dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("dist")
    return root, dist.build_all(FLAGS, root)


def test_dist_sizes(example_dist):
    root, built = example_dist
    assert set(built) == set(SLUGS)
    dist.check_sizes(built)  # each <= 5 MB, total <= 40 MB
    total = 0
    for slug, files in built.items():
        assert files and all(f.parent == root / slug for f in files)
        for f in files:
            assert f.stat().st_size <= dist.MAX_FILE
            total += f.stat().st_size
    assert total <= dist.MAX_TOTAL
    assert "TOTAL" in dist.report(built)


def test_dist_check_rejects_oversize(tmp_path):
    big = tmp_path / "big.bin"
    big.write_bytes(b"\0" * (dist.MAX_FILE + 1))
    with pytest.raises(ValueError, match="5 MB"):
        dist.check_sizes({"x": [big]})


def test_dist_main_refuses_example_flags(tmp_path, monkeypatch, capsys):
    env = tmp_path / "event.env"
    env.write_text((BOARD / "event.env.example").read_text())
    monkeypatch.setattr(dist, "build_all", lambda flags, out: pytest.fail("must not build"))
    rc = dist.main([str(env), str(tmp_path / "out")])
    assert rc == 3
    err = capsys.readouterr().err
    assert "refusing to build" in err and "still holds the example value" in err


def test_dist_main_allows_example_flags_with_flag(tmp_path, monkeypatch):
    env = tmp_path / "event.env"
    env.write_text((BOARD / "event.env.example").read_text())
    called = {}

    def fake_build_all(flags, out):
        called["flags"] = flags
        return {}
    monkeypatch.setattr(dist, "build_all", fake_build_all)
    rc = dist.main(["--allow-example", str(env), str(tmp_path / "out")])
    assert rc == 0
    assert "flags" in called


def test_dist_main_allows_real_flags_unchanged(tmp_path, monkeypatch):
    env = tmp_path / "event.env"
    env.write_text(
        "FLAG_PREFIX=bsides\n"
        "FLAG_PATIENT_ZERO=bsides{tnguyen_realdrop_mailrelay3}\n"
        "FLAG_LEAK=bsides{real_leak}\n"
        "FLAG_KEY=bsides{real_key}\n"
        "FLAG_FRONT_DOOR=bsides{aaaaaaaaaaaaaaaaaaaaaaaa}\n"
        "FLAG_LOYALTY=bsides{real_loyalty}\n"
        "FLAG_RECEIPT=bsides{real_receipt}\n"
        "FLAG_TRACKER=bsides{real_tracker_001}\n"
        "FLAG_SHIFT=bsides{real_shift}\n"
        "FLAG_BACKUP=bsides{real_backup}\n"
    )
    called = {}

    def fake_build_all(flags, out):
        called["flags"] = flags
        return {}
    monkeypatch.setattr(dist, "build_all", fake_build_all)
    rc = dist.main([str(env), str(tmp_path / "out")])
    assert rc == 0
    assert "flags" in called


CHECKLIST = BOARD / "admin-checklist.md"


def checklist_sections() -> dict[str, str]:
    parts = re.split(r"^## ", CHECKLIST.read_text(), flags=re.M)[1:]
    out = {}
    for part in parts:
        m = re.search(r"`(\w+)`\)?\s*$", part.splitlines()[0])
        if m and m.group(1) in SLUGS:
            out[m.group(1)] = part
    return out


def test_checklist_holds_no_flags():
    text = CHECKLIST.read_text()
    for body in flag_bodies():
        assert body not in text
    assert not re.search(r"\b(bsides|ctf)\{[a-z0-9_]{4,}\}", text)
    for slug in SLUGS:
        assert f"FLAG_{slug.upper()}" in text


def test_checklist_explains_flag_choice():
    text = CHECKLIST.read_text()
    for needle in ("openssl rand -hex 12", "event.env", "lowercase", "tnguyen", "letters only",
                   "[a-z0-9_]+"):
        assert needle in text, needle


def test_checklist_per_challenge(example_dist):
    _, built = example_dist
    secs = checklist_sections()
    assert set(secs) == set(SLUGS)
    for slug, sec in secs.items():
        assert f"Category: {CATEGORY[slug]}" in sec
        assert f"Points: {POINTS[slug]}" in sec
        assert f"Release: 2026-12-11 {WAVE[slug]} America/New_York ({UTC[WAVE[slug]]} UTC)" in sec
        assert f"Flag key: `FLAG_{slug.upper()}`" in sec
        names = [f.name for f in built[slug]]
        for n in names:
            assert f"`dist/{slug}/{n}`" in sec, (slug, n)
        listed = re.findall(r"`dist/" + slug + r"/([^`]+)`", sec)
        assert sorted(listed) == sorted(names)
        for i, c in enumerate(hints(slug), 1):
            assert f"Hint {i}: cost {c}" in sec, (slug, i)
        assert len(re.findall(r"Hint \d+: cost", sec)) == len(hints(slug))
        if slug in STORY:
            assert f"Story: Pretzel Works, step {STORY[slug]} of 3" in sec
        else:
            assert "Story: none (standalone)" in sec
        pasted = re.search(r"```text\n(.*?)```", sec, re.S).group(1)
        assert re.sub(r"\s+", " ", pasted).strip() == board_text(slug), slug


def test_addresses_match_readmes(example_dist):
    _, built = example_dist
    key = addresses.key_addresses(built["key"][0], FLAGS)
    text = readme("key")
    for name in ("routine", "table", "buffer", "breakpoint", "table_file_offset"):
        assert f"0x{key[name]:x}" in text, (name, hex(key[name]))
    loy = addresses.loyalty_addresses(built["loyalty"][0])
    text = readme("loyalty")
    for abi, vals in loy.items():
        for name, v in vals.items():
            assert f"0x{v:x}" in text, (abi, name, hex(v))
    assert "make addresses" in readme("key") and "make addresses" in readme("loyalty")
