PY ?= python3
RUN := PYTHONPATH=src $(PY) -m sneer

.PHONY: all install snapshot download update data basket band tracker rates track test
# `make all`: tests, then rebuild everything from the downloaded raw files (run `make download` first in a fresh clone).
all: test data basket band tracker rates

install:
	$(PY) -m pip install -q -r requirements.txt

snapshot:   ## restore the dated 8 Dec 2026 FX inputs (hash-checked), then rebuild offline
	$(RUN) snapshot

download:   ## fetch every raw file from MAS, SingStat and the New York Fed (about 5 minutes)
	$(RUN) download

update:     ## refresh S$NEER, decisions and the current year of daily FX
	$(RUN) update

data:
	$(RUN) data

basket:     ## Phase 2: basket weights, fit statistics, charts
	$(RUN) basket

band:       ## Phase 3: estimated policy band and position in band
	$(RUN) band

tracker:    ## Phase 4: daily proxy, daily position in band, event study
	$(RUN) tracker

rates:      ## Phase 5: SORA vs USD rates, band slope and position, CIP check
	$(RUN) rates

track:      ## one command: download the latest data and rebuild everything (use `track OFFLINE=1` to skip the download)
	$(RUN) track $(if $(OFFLINE),--offline,)

test:
	$(PY) -m pytest -q
