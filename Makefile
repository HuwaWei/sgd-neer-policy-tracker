PY ?= python3
RUN := PYTHONPATH=src $(PY) -m sneer

.PHONY: all install download update data test
# `make all`: tests, then rebuild derived data from the cached raw files.
all: test data

install:
	$(PY) -m pip install -q -r requirements.txt

download:   ## fetch every raw file from MAS and SingStat (about 2 minutes)
	$(RUN) download

update:     ## refresh S$NEER, decisions and the current year of daily FX
	$(RUN) update

data:
	$(RUN) data

test:
	$(PY) -m pytest -q
