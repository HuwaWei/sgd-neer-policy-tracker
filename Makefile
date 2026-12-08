PY ?= python3
RUN := PYTHONPATH=src $(PY) -m sneer

.PHONY: all install download update data basket band test
# `make all`: tests, then rebuild everything from the cached raw files.
all: test data basket band

install:
	$(PY) -m pip install -q -r requirements.txt

download:   ## fetch every raw file from MAS and SingStat (about 2 minutes)
	$(RUN) download

update:     ## refresh S$NEER, decisions and the current year of daily FX
	$(RUN) update

data:
	$(RUN) data

basket:     ## Phase 2: basket weights, fit statistics, charts
	$(RUN) basket

band:       ## Phase 3: estimated policy band and position in band
	$(RUN) band

test:
	$(PY) -m pytest -q
