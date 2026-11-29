# aura.

**Don't lose the aura.**

A self-grading Jenkins pipeline. Tests, coverage, image size and vulns
become one score. If that score is worse than the last release, the
deploy never happens.

This repository is the coursework for the Horizon Jenkins CI/CD final
project (solo, Samer Gassouma, Engineering in Business Computing — I2).
The app the pipeline ships is a small **Horizon average calculator**
(ECTS-weighted 0–20 grades).

[![status](https://img.shields.io/badge/status-concept%20·%20coursework-ffcf5a?labelColor=06142b)](docs/PLAN.md)
[![stack](https://img.shields.io/badge/stack-FastAPI%20%7C%20pytest%20%7C%20Jenkins%20%7C%20Docker-5ee7ff?labelColor=06142b)](docs/ARCHITECTURE.md)
[![gate](https://img.shields.io/badge/gate-aura.%20score-5ee7ff?labelColor=06142b)](docs/SCORECARD.md)

## Pitch and site

- Live pitch: <https://aura-pitch-ten.vercel.app>
- Live site: <https://aura-site-ecru.vercel.app>
- Pitch PDF: [docs/Aura_Pitch.pdf](docs/Aura_Pitch.pdf)

Numbers in the pitch are labelled as examples or estimates. Weights in
`aura.config.yml` are a planning assumption — see [docs/SCORECARD.md](docs/SCORECARD.md).

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# tests + coverage
make test

# run the API
make run
# open http://127.0.0.1:8000/docs
```

Try an average:

```bash
curl -s http://127.0.0.1:8000/v1/average \
  -H 'content-type: application/json' \
  -d '{"modules":[{"name":"CI/CD","grade":16,"credits":5},{"name":"Databases","grade":12,"credits":5}]}'
```

Run the scorer (no baseline = first deploy, exit 0):

```bash
pytest --cov=app --cov=scorecard --cov-report=xml:coverage.xml --junitxml=reports/junit.xml
python scripts/aura_score.py \
  --junit reports/junit.xml \
  --coverage coverage.xml \
  --image-size-bytes $((150*1024*1024)) \
  --out reports/aura_score.json
```

Image and compose (when Docker is available):

```bash
docker build -t aura-api:local .
docker compose up -d --build
# optional Prometheus + Grafana
docker compose --profile observe up -d
```

Local Jenkins controller + `docker` agent: [jenkins/README.md](jenkins/README.md).

## Pipeline stages

The `Jenkinsfile` is declarative and expects an agent labelled `docker`:

1. **Checkout**
2. **Build & test** — pytest, coverage XML, JUnit
3. **Docker image** — build, record size
4. **Trivy scan** — JSON report (does not fail the job by itself)
5. **aura. score** — compares this build to `scores/last_release.json` and **fails if the aura dropped**
6. **Push to registry** — on `main` only, after the gate passes, as `samer2409/aura:<build-number>` and `:latest` (Jenkins credential `dockerhub`)
7. **Deploy** — `docker compose` of the app, on `main`, only if the gate passed
8. **Health check** — `/health`, or freeze (`AURA_FREEZE=1`) and do not promote the baseline

## Layout

```
app/                Horizon average calculator (FastAPI)
scorecard/          Pure math for the aura. gate
scripts/            aura_score.py CLI, healthcheck.sh
tests/              App, API, and scorer tests
aura.config.yml     Weights and thresholds (est.)
Jenkinsfile         Declarative pipeline
Dockerfile          Runtime image for the app
docker-compose.yml  Deploy target (+ observe profile)
jenkins/            Local controller + agent, JCasC, plugins
monitoring/         Prometheus + Grafana dashboard
docs/               PLAN, ARCHITECTURE, SCORECARD, pitch PDF
scores/             Last-ship baseline (written by a passing gate)
```

## Docs

- [docs/PLAN.md](docs/PLAN.md) — five units, weekly milestones
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — mermaid of the stack
- [docs/SCORECARD.md](docs/SCORECARD.md) — formula, first deploy, flakes, override, freeze

## Author

Samer Gassouma — Horizon School of Digital Technologies.
Contact: samer.samm12@gmail.com
