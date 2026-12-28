# Any Python 3.12 or newer: make PYTHON=python3.12 ...
PYTHON ?= python3
FLAGS ?= ../flags.2026.env
PI_ENV ?= ../pi-hub/event.2026.env
VENV := .venv
PY := $(VENV)/bin/python

.PHONY: venv test check-tools dist dist-rehearsal addresses archive

venv: $(VENV)/.stamp

$(VENV)/.stamp: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install -q -r requirements.txt
	touch $@

test: venv
	$(PY) -m pytest -q

check-tools:
	scripts/check-tools.sh

# Build every challenge from $(FLAGS) into dist/<slug>/ and print the size report.
dist: venv
	$(PY) -m lib.dist "$(FLAGS)" dist

# Rehearsal only: builds with event.env.example's dummy flags. Never use for a real event.
dist-rehearsal: venv
	$(PY) -m lib.dist --allow-example event.env.example dist-rehearsal

# Print the addresses/offsets the Key and Loyalty walkthroughs quote, for the flags in $(FLAGS).
addresses: venv
	$(PY) -m lib.addresses "$(FLAGS)"

# Build, solve, and write both importable archives plus SHA256SUMS to ../dist/.
archive: venv
	$(PY) -m lib.archive "$(FLAGS)" "$(PI_ENV)" ../dist
