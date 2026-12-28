"""Build the event archives that OWASP CTF in a Box imports.

    python -m lib.archive <flags.env> <pi.env> <out-dir>

Writes three files to <out-dir>:

    bsides-philly-2026-online.json   the nine online challenges
    bsides-philly-2026-full.json     those plus the four On Site challenges
    SHA256SUMS

Every challenge is generated from the flags and then solved from its files; a
solver that does not return the expected flag stops the build. Board text, hints
and points come from the two admin checklists. The archives hold every flag in
plain text.
"""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import re
import sys
import tempfile
from pathlib import Path

from lib import dist
from lib.config import SLUGS, Flags, load_flags

BOARD = Path(__file__).resolve().parent.parent
PI_HUB = BOARD.parent / "pi-hub"
sys.path.append(str(PI_HUB))
from hub.config import Config, load_config as load_pi  # noqa: E402

EVENT_VERSION = 3    # the kit's event-io.ts, v2.1.0
CLASSIC_VERSION = 2  # the kit's classic-io.ts: attachments and stories, no release times
EVENT = {"name": "BSides Philly 2026 CTF", "timeZone": "America/New_York"}
SETTINGS = {"hintsEnabled": True, "hintCost": 30, "hintsMinSolves": 0, "enabledModuleIds": ["classic"]}
CHAIN = ("patient_zero", "leak", "key")
# Values written into the checklists' text, swapped when the env files differ.
TEXT_PREFIX, TEXT_SSID, TEXT_ADDR = "bsides{", "BSides-OWASP-CTF", "10.42.0.1"


def _sections(path: Path) -> list[tuple[str, str, str]]:
    """(title, slug, body) for each '## N. Title (`slug`)' section, in file order."""
    parts = re.split(r"^## (?=.*$)", path.read_text(), flags=re.M)[1:]
    out = []
    for part in parts:
        m = re.match(r"\d+\. (.+?) \(`(\w+)`\)\n", part)
        if m:
            out.append((m.group(1), m.group(2), part))
    return out


def _field(slug: str, section: str, name: str) -> str:
    m = re.search(rf"^- {re.escape(name)}: (.+)$", section, re.M)
    if not m:
        raise ValueError(f"{slug}: the checklist has no '{name}' line")
    return m.group(1)


def _challenge(cid: str, title: str, slug: str, section: str, order: int, flag: str,
               description: str, hint: str) -> dict:
    if not description or not hint:
        raise ValueError(f"{slug}: the checklist has no board text or no hint")
    return {"id": cid, "title": title, "category": _field(slug, section, "Category"),
            "description": description, "points": int(_field(slug, section, "Points")),
            "order": order, "flag": flag, "caseSensitive": True, "hint": hint}


def online(flags: Flags, built: dict[str, list[Path]]) -> tuple[list[dict], list[dict]]:
    """The nine online challenges, and the bytes of their files."""
    challenges, files = [], []
    for order, (title, slug, sec) in enumerate(_sections(BOARD / "admin-checklist.md"), 1):
        text = re.search(r"```text\n(.*?)\n```", sec, re.S)
        hint = "\n\n".join(re.findall(r"^- Hint \d+: cost \d+\. (.+)$", sec, re.M))
        cid = "pz-" + slug.replace("_", "-")
        body = text.group(1).replace(TEXT_PREFIX, flags.prefix + "{") if text else ""
        challenge = _challenge(cid, title, slug, sec, order, getattr(flags, slug), body, hint)
        challenge["attachments"] = []
        for path in built[slug]:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            challenge["attachments"].append({"name": path.name, "size": len(data), "sha256": digest})
            files.append({"item": cid, "sha256": digest, "bytes": base64.b64encode(data).decode()})
        challenges.append(challenge)
    if {c["id"] for c in challenges} != {"pz-" + s.replace("_", "-") for s in SLUGS}:
        raise ValueError("the board checklist does not list exactly the built challenges")
    return challenges, files


def on_site(pi: Config, first_order: int) -> list[dict]:
    """The four On Site challenges, matching the Pi hub's config."""
    def local(text: str) -> str:
        return (text.replace(TEXT_PREFIX, pi.flag_prefix + "{")
                .replace(TEXT_SSID, pi.main_ssid).replace(TEXT_ADDR, pi.pi_addr))

    out = []
    for order, (title, slug, sec) in enumerate(_sections(PI_HUB / "print/admin-checklist.md"), first_order):
        hint, text = re.findall(r"```text\n(.*?)\n```", sec, re.S)
        out.append(_challenge(f"os-{slug}", title, slug, sec, order, getattr(pi, f"flag_{slug}"),
                              local(text), local(hint)))
    return out


def make_bundle(flags: Flags, built: dict[str, list[Path]], pi: Config | None = None) -> dict:
    """One archive: online only, or with the On Site set when `pi` is given."""
    challenges, files = online(flags, built)
    stories = [{"id": "pretzel-works", "title": "Pretzel Works", "intro": "",
                "steps": ["pz-" + s.replace("_", "-") for s in CHAIN]}]
    if pi is not None:
        if pi.flag_prefix != flags.prefix:
            raise ValueError("FLAG_PREFIX differs between the flags file and the Pi env file")
        challenges += on_site(pi, len(challenges) + 1)
        stories.append({"id": "back-office", "title": "Back Office", "intro": "",
                        "steps": ["os-captive", "os-backoffice"]})
    return {
        "version": EVENT_VERSION,
        "kind": "archive",
        "event": dict(EVENT),
        "settings": dict(SETTINGS),
        "classic": {"version": CLASSIC_VERSION,
                    "categories": list(dict.fromkeys(c["category"] for c in challenges)),
                    "challenges": challenges, "stories": stories},
        "attachmentFiles": files,
    }


def check_solvers(flags: Flags, built: dict[str, list[Path]]) -> None:
    """Solve every built challenge from its files, holding only the earlier chain flags."""
    for slug, files in built.items():
        known = {"_prefix": flags.prefix}
        if slug in CHAIN:
            known.update({s: getattr(flags, s) for s in CHAIN[:CHAIN.index(slug)]})
        solver = importlib.import_module(f"challenges.{slug}.solve")
        if solver.solve(files, known) != getattr(flags, slug):
            raise ValueError(f"{slug}: the solver did not return the expected flag")


def write_all(bundles: dict[str, dict], out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths, sums = [], []
    for name, bundle in bundles.items():
        path = out / f"bsides-philly-2026-{name}.json"
        path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        paths.append(path)
    (out / "SHA256SUMS").write_text("".join(sums))
    return paths


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python -m lib.archive <flags.env> <pi.env> <out-dir>", file=sys.stderr)
        return 2
    flags_env, pi_env, out = (Path(a) for a in argv)
    try:
        error = dist.check_not_example(flags_env)
        if error:
            raise ValueError(error)
        flags, pi = load_flags(flags_env), load_pi(str(pi_env))
        with tempfile.TemporaryDirectory() as tmp:
            built = dist.build_all(flags, Path(tmp))
            dist.check_sizes(built)
            check_solvers(flags, built)
            bundles = {"online": make_bundle(flags, built), "full": make_bundle(flags, built, pi)}
        paths = write_all(bundles, out)
    except (ValueError, OSError) as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"solved all {len(built)} online challenges")
    for path, bundle in zip(paths, bundles.values()):
        cs = bundle["classic"]["challenges"]
        print(f"{path}: {len(cs)} challenges, {sum(c['points'] for c in cs)} points, {path.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
