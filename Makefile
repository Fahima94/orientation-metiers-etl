PY ?= python

.PHONY: install extract transform load all quality specialites rapide app test clean

install:
	$(PY) -m pip install -r requirements.txt

extract:
	$(PY) -m orientation_etl extract

transform:
	$(PY) -m orientation_etl transform

load:
	$(PY) -m orientation_etl load

all:
	$(PY) -m orientation_etl all

quality:
	$(PY) -m orientation_etl quality

specialites:
	$(PY) -m orientation_etl specialites

rapide:
	$(PY) -m orientation_etl rapide

app:
	streamlit run app/explorer.py

test:
	$(PY) -m pytest -q

clean:
	rm -rf data/*.sqlite data/raw/*
