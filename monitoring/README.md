# Monitoring

`docker compose --profile observe up -d` starts Prometheus (9090) and Grafana
(3000) next to the app. Grafana is provisioned with the `aura. — API` dashboard
and the Prometheus datasource.

The freeze in unit 5 is not a Grafana webhook in this repo: a failed post-deploy
health check, or `AURA_FREEZE=1` on the Jenkins job, holds the line and refuses
to promote the baseline. A later iteration can hook a Prometheus alert to that
same flag. See `docs/SCORECARD.md`.
