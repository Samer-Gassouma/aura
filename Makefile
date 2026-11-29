.PHONY: test cov run score clean

PY ?= .venv/bin/python
PIP ?= .venv/bin/pip

.venv:
	python3 -m venv .venv
	$(PIP) install -U pip
	$(PIP) install -r requirements-dev.txt

test: .venv
	.venv/bin/pytest --cov=app --cov=scorecard --cov-report=term-missing --cov-report=xml:coverage.xml --junitxml=reports/junit.xml
	@mkdir -p reports

cov: test

run: .venv
	.venv/bin/uvicorn app.main:app --reload --port 8000

score: .venv
	@mkdir -p reports
	$(PY) scripts/aura_score.py \
		--junit reports/junit.xml \
		--coverage coverage.xml \
		--image-size-bytes $$((150*1024*1024)) \
		--out reports/aura_score.json

clean:
	rm -rf .venv .pytest_cache .coverage coverage.xml htmlcov reports/junit.xml reports/aura_score.json
