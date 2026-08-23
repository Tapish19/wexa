PYTHON ?= python

.PHONY: setup doctor prepare test run report all

setup:
	$(PYTHON) -m pip install -e ".[dev]"

doctor:
	$(PYTHON) benchmark.py doctor

prepare:
	$(PYTHON) benchmark.py prepare

test:
	$(PYTHON) -m pytest

run:
	$(PYTHON) benchmark.py run --platform all

report:
	$(PYTHON) benchmark.py report

all:
	$(PYTHON) benchmark.py all --platform all
