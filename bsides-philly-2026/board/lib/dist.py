"""Build every challenge from an env file into <out>/<slug>/ and report sizes.

    python -m lib.dist [--allow-example] [event.env] [dist-dir]

Real flags come only from event.env (gitignored); dist/ is gitignored too.
Refuses to build (exit 3) when any FLAG_* in the chosen env still matches
event.env.example's dummy value, unless --allow-example is given (rehearsal
builds only: never for a real event).
"""
from __future__ import annotations

import importlib
import shutil
import sys
from pathlib import Path

from lib.config import SLUGS, Flags, _parse, load_flags

MAX_FILE = 5 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024
BOARD = Path(__file__).resolve().parent.parent


def build_all(flags: Flags, out: Path) -> dict[str, list[Path]]:
    """Build each slug into out/<slug>/ (cleared first); returns the files per slug."""
    out = Path(out)
    built: dict[str, list[Path]] = {}
    for slug in SLUGS:
        target = out / slug
        shutil.rmtree(target, ignore_errors=True)
        gen = importlib.import_module(f"challenges.{slug}.gen")
        built[slug] = [Path(p) for p in gen.build(flags, target)]
    return built


def check_sizes(built: dict[str, list[Path]]) -> int:
    """Raise ValueError if any file is over 5 MB or the total over 40 MB; returns the total."""
    total = 0
    for slug, files in built.items():
        for f in files:
            size = f.stat().st_size
            if size > MAX_FILE:
                raise ValueError(f"{slug}/{f.name} is {size} bytes, over the 5 MB cap")
            total += size
    if total > MAX_TOTAL:
        raise ValueError(f"total {total} bytes is over the 40 MB cap")
    return total


def report(built: dict[str, list[Path]]) -> str:
    lines = [f"{'challenge':<14}{'file':<28}{'bytes':>10}"]
    total = 0
    for slug, files in built.items():
        for f in files:
            size = f.stat().st_size
            total += size
            lines.append(f"{slug:<14}{f.name:<28}{size:>10}")
    lines.append(f"{'TOTAL':<42}{total:>10}  (caps: 5 MB each, 40 MB total)")
    return "\n".join(lines)


def check_not_example(env: Path, example: Path = BOARD / "event.env.example") -> str | None:
    """Return an error message if any FLAG_* in `env` still equals `example`'s value."""
    example_values = _parse(example)
    chosen_values = _parse(env)
    for slug in SLUGS:
        key = f"FLAG_{slug.upper()}"
        if key in chosen_values and key in example_values and chosen_values[key] == example_values[key]:
            return f"refusing to build: {key} still holds the example value"
    return None


def main(argv: list[str]) -> int:
    allow_example = False
    args: list[str] = []
    for arg in argv:
        if arg == "--allow-example":
            allow_example = True
        else:
            args.append(arg)
    env = Path(args[0]) if args else BOARD / "event.env"
    out = Path(args[1]) if len(args) > 1 else BOARD / "dist"
    if not env.exists():
        print(f"missing {env}: copy event.env.example to event.env and set the real flags",
              file=sys.stderr)
        return 2
    if not allow_example:
        error = check_not_example(env)
        if error is not None:
            print(error, file=sys.stderr)
            return 3
    built = build_all(load_flags(env), out)
    print(report(built))
    try:
        check_sizes(built)
    except ValueError as exc:
        print(f"SIZE CHECK FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"ok: every file <= 5 MB, total <= 40 MB; built into {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
