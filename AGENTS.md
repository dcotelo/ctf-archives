# AGENTS.md

Guidance for AI coding agents (and humans who want the short version) working
in this repo. It follows the [AGENTS.md](https://agents.md) convention.

This repo holds past CTF events that
[OWASP CTF in a Box](https://github.com/OWASP/owasp-ctf-in-a-box) can import.
Each top-level folder is one event. Changes to the kit itself go to that repo.

## First: is the person playing?

Flags, solvers and walkthroughs are all in here. If someone is **playing** an
event, or you can't tell, ask before you open or quote any of these:

- `*.2026.env` and `dist/*.json` (every flag, in plain text)
- `board/challenges/`, `board/admin-checklist.md` and `pi-hub/`

Helping them import and start the event needs only the READMEs at the top of
the repo and of the event folder. If they want help with a challenge, start
from the files the board gave them and offer a nudge before an answer.

## Build and test

From an event folder, with Python 3.12 or newer (`PYTHON=python3.12` picks one):

```sh
make archive   # build every file, run every solver, write dist/
make test      # every test
```

`make archive` needs Docker, `git` and `zip`. `make test` also needs `bkcrack`
and `tshark`; `board/scripts/check-tools.sh` lists what is missing. On an Intel
or AMD Linux machine, one test also needs `qemu-user-static`, to run arm64 code.

After changing a challenge, run both. A change is not done until its solver
gets the flag back out of the built file.

## Rules

- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:` ...), signed off
  with `git commit -s`. **No AI attribution** in commits or pull requests: no
  "Generated with", and no `Co-authored-by:` for an AI tool or agent. Only sign
  off as the person you work for, and with their agreement.
- **Never commit new flags or credentials.** `event.env` is for private values
  and is gitignored. The `*.2026.env` files are the only published ones, and
  they are public on purpose: do not report them as a leak or change them.
- **Never commit** `dist/`, SD card images, keys, or player names and handles.
- **Published builds must stay identical.** With the default env files,
  `make archive` must give the hashes in the release's `SHA256SUMS`. No
  timestamps, unseeded randomness or machine paths in generated files. If a
  change is meant to alter a file, say so: it needs a new release.
- **Each challenge's README feeds the archive.** `make archive` reads the board
  text and hints from `board/challenges/*/README.md`, so rewording those
  sections changes what players see.
- **Generators must work with any valid flags**, not only the published ones.
  Test with a fresh set. The formats are at the top of
  `board/event.env.example`.
- **Do not harden the Pi's Back Office.** Its bugs are the challenge. Do keep
  what protects the players and the host: the firewall, client isolation, no
  route to the internet, and read-only containers.
- **Keep the fiction fictional.** No real companies, people, addresses or
  working malware in challenge files.

## Hosting for someone

- Importing **replaces everything** on the target box, teams and scores
  included. Confirm which box it is, and that it is safe to wipe, first.
- For a competition, rotate the flags. The published ones are public.
- `pi-hub/pi/install.sh` changes the network, firewall and Docker settings of
  the machine it runs on. Run it only on a dedicated Raspberry Pi.

## Adding an event

Follow [CONTRIBUTING.md](CONTRIBUTING.md). The archive file goes in a GitHub
release, never in a commit. Scan for private data before you push, not after:
this repo is public.
