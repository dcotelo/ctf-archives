# Build the importable archives, or run every test. See README.md.
FLAGS ?= flags.2026.env
PI_ENV ?= pi-hub/event.2026.env
PYTHON ?= python3

.PHONY: archive test

# Writes dist/bsides-philly-2026-{online,full}.json and dist/SHA256SUMS.
archive:
	$(MAKE) -C board archive PYTHON="$(PYTHON)" FLAGS="$(abspath $(FLAGS))" PI_ENV="$(abspath $(PI_ENV))"

test:
	$(MAKE) -C board test PYTHON="$(PYTHON)"
	cd pi-hub && { [ -x .venv/bin/python ] || $(PYTHON) -m venv .venv; } && \
	  .venv/bin/python -m pip install -q -r requirements-dev.txt && .venv/bin/python -m pytest -q
