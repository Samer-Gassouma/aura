# aura. pipeline evidence

Captured from the lab Jenkins on this box (`http://127.0.0.1:8080`, not exposed to the internet) and from the public Docker Hub API.

## Green path (main)

- `console-green-main-1.log` — first SUCCESS. Tests 30/30, coverage 89.27, image built, deployed, health OK, pushed `samer2409/aura:1` and `:latest`. Trivy crashed while downloading its DB, so vulns were scored as 100 by mistake (first-ship 97.32).
- `console-green-main-4.log` — later SUCCESS after an honest rebaseline. Score **77.32**, gate **pass**, then Deploy → Health check → Push of `samer2409/aura:4` and `:latest`.
- `green-aura-score.json` / `green-aura-score-main-4.json` — archived scorecards.
- `dockerhub-tags-after-green.json` / `dockerhub-tags-after-green-main-4.json` — public Hub tags. After #4, `latest` and `4` share digest `sha256:6df16799f116cf57d41d12d432338d580b9b3967eb6178b649b594e4ee73e158`.

## Gate (blocked, no push)

- `console-main-3-gate-fail.log` — main #3 compared a complete Trivy scan (77.32) against the inflated 97.32 baseline and failed the gate. Deploy / Health / Push were skipped.
- `console-demo-worse-score-1.log` — branch `demo/worse-score` (not merged). Coverage dropped to 20.14, score 60.03, gate fail, exit 2. Push / Deploy / Health skipped. Hub `latest` was not updated by this build.
- `jenkins-blueocean-worse-score.png` — headless Chrome shot of Blue Ocean for that blocked run.

## Observability

- `prometheus-targets.png` — headless Chrome shot: `aura-api` (`app:8000/metrics`) and Prometheus itself are **UP**.
- `prometheus-targets.json` / `prometheus-query-snapshot.json` — API confirmation that `aura_up=1` is scraped.
- `grafana-metrics-from-prometheus.png` — charts of the same Prometheus series Grafana is provisioned to show. A live Grafana UI screenshot was not captured because headless Chrome hung on the kiosk dashboard (the app is up at `http://127.0.0.1:3000/d/aura-api`).

## Stage summary

- `jenkins-stages-from-api.png` and `jenkins-wfapi-stages.json` — stage status from Jenkins `wfapi` (not a live Stage View screenshot; classic Jenkins pages also hung headless Chrome because of SSE/websocket widgets). After a gate failure, Jenkins reports later stages as failed; the consoles show they were skipped and the image was not pushed.

Token values from `dockerhub` credentials are redacted in every console log. The Docker Hub token was never committed.
