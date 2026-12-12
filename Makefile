# ZombieWatch pipeline. Run `make help` to see every target.
# Each step runs one numbered script in src/. Steps run in order with `make all`.

# The Python used to create the venv: python3.11 on PATH, else one installed by
# `uv python install 3.11`. Override with: make setup SYSTEM_PYTHON=python3.12
SYSTEM_PYTHON ?= $(shell command -v python3.11 2>/dev/null || uv python find 3.11 2>/dev/null || echo python3.11)
VENV := .venv
PY := $(VENV)/bin/python

.PHONY: help setup download perimeters detections labels weather features model lachman dashboard export serve all

help:
	@echo "make setup       create .venv (Python 3.11+) and install requirements.txt"
	@echo "make download    01  get FRAP, USFS, check FIRMS files      -> data/raw/"
	@echo "make perimeters  02  clean fire perimeters                  -> data/processed/fires.geojson"
	@echo "make detections  03  join FIRMS detections to fires         -> data/processed/detections_by_fire.parquet"
	@echo "make labels      04  label reignitions (origin rule)        -> data/processed/labels.csv"
	@echo "make weather     05  Open-Meteo wind/humidity per fire      -> data/raw/weather/"
	@echo "make features    06  simple fire-level features             -> data/processed/features.csv"
	@echo "make model       07  train, time-split test, metrics, charts -> results/"
	@echo "make lachman     08  Lachman Jan 1-8 2025 replay            -> results/lachman_replay.*"
	@echo "make dashboard   09  export map layers                       -> dashboard/data/"
	@echo "make serve       open the dashboard at http://localhost:8000"
	@echo "make all         run 01, 02, 04-07, 09 in order (03 and 08 wait for FIRMS)"

setup:
	@$(SYSTEM_PYTHON) -c "import sys; assert sys.version_info >= (3, 11), 'Need Python 3.11+, found ' + sys.version.split()[0]" \
		|| { echo "Install Python 3.11+ (easiest: brew install uv && uv python install 3.11), or run: make setup SYSTEM_PYTHON=<your python>"; exit 1; }
	$(SYSTEM_PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt

download:
	$(PY) src/01_download.py

perimeters:
	$(PY) src/02_clean_perimeters.py

detections:
	$(PY) src/03_join_detections.py

labels:
	$(PY) src/04_label_reignitions.py

weather:
	$(PY) src/05_weather.py

features:
	$(PY) src/06_features.py

model:
	$(PY) src/07_train_eval.py

lachman:
	$(PY) src/08_lachman_replay.py

dashboard:
	$(PY) src/09_export_dashboard.py

export: dashboard   # PLAN.md calls this step `make export`

serve:
	@echo "Dashboard: http://localhost:8000"
	cd dashboard && ../$(PY) -m http.server 8000

all: download perimeters labels weather features model dashboard
