# Architecture — aura.

Planned stack for the five course units. This is a 3D-documented concept
in the [pitch](https://aura-pitch-ten.vercel.app) (sheets 06 and 08) and
a concrete layout in this repository. It is not a claim that a production
platform already exists.

```mermaid
flowchart TB
  subgraph Source
    Dev[Samer / git push]
    GH[GitHub: Samer-Gassouma/aura]
  end

  subgraph "U3 — CI on agents"
    Ctrl[Jenkins controller]
    Agent["Agent label: docker"]
  end

  subgraph "U2 — signals"
    Test[pytest + coverage.xml]
    Img[Docker image]
    Scan[Trivy report]
  end

  subgraph "U4 — the gate"
    Score["aura. score\n(scripts/aura_score.py)"]
    Base[(last_release.json)]
    Reg[Registry]
    Target[docker compose target]
  end

  subgraph "U5 — observe / freeze"
    Health[healthcheck.sh]
    Prom[Prometheus]
    Graf[Grafana]
    Freeze[Hold the line\nno baseline update]
  end

  Dev --> GH
  GH --> Ctrl
  Ctrl --> Agent
  Agent --> Test --> Score
  Agent --> Img --> Score
  Img --> Scan --> Score
  Base --> Score
  Score -->|"score >= last ship, or first deploy"| Reg
  Score -->|"score >= last ship, or first deploy"| Target
  Score -->|"worse, and no override"| Freeze
  Target --> Health
  Health -->|ok| Prom
  Health -->|fail| Freeze
  Prom --> Graf
  Health -->|ok, promote baseline| Base
```

## Layers (bottom to top)

| Id | Layer | In this repo |
|----|--------|----------------|
| L0 | Git | This GitHub repository |
| L1 | Jenkins controller | `jenkins/docker-compose.yml` + `jenkins/casc.yaml` |
| L2 | Agents | Permanent inbound agent, label `docker` |
| L3 | Registry | Optional `registry` profile; push is opt-in (`AURA_PUSH=1`) |
| L4 | Scan | pytest-cov + Trivy JSON in the `Jenkinsfile` |
| L5 | aura. gate | `scripts/aura_score.py`, `aura.config.yml`, `scores/last_release.json` |
| L6 | CD target | root `docker-compose.yml` (`app` service) |
| L7 | Observe | `monitoring/prometheus.yml`, Grafana dashboard |
| L8 | Freeze | Failed health check or `AURA_FREEZE=1`; baseline not promoted |

## Runtime

The app is a single FastAPI process (`uvicorn app.main:app`) on port 8000.
It is stateless. `/health` and `/metrics` are the only endpoints the
pipeline and Prometheus need to care about.

The Jenkins controller does not run builds (`numExecutors: 0`). Work
happens on the `docker` agent, which is expected to have a Docker CLI
(and, in the local compose file, a bind-mounted docker socket). That
socket is a lab convenience and a privilege — see `jenkins/README.md`.
