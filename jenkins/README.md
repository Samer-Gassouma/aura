# Local Jenkins for aura.

This folder brings up a Jenkins LTS controller with Configuration as Code and
a permanent inbound agent labelled `docker`. The `Jenkinsfile` at the repo
root is written for that label.

```bash
docker compose -f jenkins/docker-compose.yml up -d
# open http://localhost:8080  (admin / aura unless you overrode the env)
```

After the first boot, copy the agent secret from **Manage Jenkins → Nodes →
docker-agent** into `JENKINS_SECRET` (or a local `jenkins/agent.secret` that
you do not commit) and restart the agent.

The default password is for a laptop lab only. Do not expose port 8080 to
the internet with these defaults.

The pipeline job `aura` is seeded from `casc.yaml` and points at
`https://github.com/Samer-Gassouma/aura.git`.
