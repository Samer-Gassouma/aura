# Plan — aura. (Horizon Jenkins CI/CD)

Solo project, Samer Gassouma, Horizon School of Digital Technologies,
Engineering in Business Computing (I2). Professors agreed this is a
one-person team.

The product is a self-grading pipeline: four signals (tests, coverage,
image size, vulns) collapse into one **aura** score. If aura this build
is worse than aura of the last ship, Jenkins fails the deploy stage.
The app the pipeline ships is a small Horizon average calculator.

Weights, targets and example numbers in this repo are a **planning
assumption**, not measured production metrics. See `docs/SCORECARD.md`.

Live materials (design, not the running Jenkins):

- Pitch: <https://aura-pitch-ten.vercel.app>
- Site: <https://aura-site-ecru.vercel.app>
- Pitch PDF: [Aura_Pitch.pdf](./Aura_Pitch.pdf)

## The five course units

| Unit | Course focus | What this repo delivers | Milestone (planned week) |
|------|----------------|-------------------------|---------------------------|
| **U1 — Idea / app** | A small app worth grading | FastAPI Horizon average calculator (`app/`), OpenAPI at `/docs`, `/health` | Week 1: app runs locally, one happy-path request |
| **U2 — Tests + image** | Automated tests, coverage, a Docker image with a size you can track | `tests/`, pytest-cov, `Dockerfile`, size written by `docker image inspect` | Week 2: tests green, image builds, coverage XML in `reports/` |
| **U3 — CI on agents** | Jenkins controller + agents, the pipeline runs for real | `Jenkinsfile`, `jenkins/docker-compose.yml`, JCasC, plugins, agent label `docker` | Week 3: controller up, `aura` job checks out and runs Build & test on the agent |
| **U4 — CD** | A deploy target, only reachable if the aura holds | `docker-compose.yml` deploy stage, registry push (opt-in `AURA_PUSH=1`), aura. score gate before push/deploy | Week 4: a passing score deploys; a worse score stops before the target |
| **U5 — Monitor / freeze** | Prometheus, Grafana, a freeze if runtime goes bad | `monitoring/`, post-deploy `scripts/healthcheck.sh`, `AURA_FREEZE=1` holds the line and does not promote the baseline | Week 5: scrape `/metrics`, dashboard loads, a failed health check leaves last ship unchanged |

## Weekly notes

These are targets, not a claim that each week is already signed off on a
classroom Jenkins.

1. **Week 1.** App + README + this plan. The idea is stable: one score, one gate.
2. **Week 2.** Tests and the image are the two signals that already exist without Jenkins. Coverage is a first-class artifact.
3. **Week 3.** Move the same commands into the `Jenkinsfile` and run them on an agent with the `docker` label, not on a laptop-only script.
4. **Week 4.** Wire the scorer (`scripts/aura_score.py`, `aura.config.yml`) between "we have signals" and "we may deploy". First deploy establishes the baseline.
5. **Week 5.** Observe the running app. If health fails or a freeze is set, do not update `scores/last_release.json`.

## Out of scope (honest)

- A shared production cluster, real users, or a company SLA.
- Claiming a live Jenkins URL until the classroom controller is up.
- Invented traction or historical scores. The first baseline is whatever the first green pipeline run computes.
