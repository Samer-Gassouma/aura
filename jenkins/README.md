# Local Jenkins for aura.

This folder brings up a Jenkins LTS controller with Configuration as Code and
a permanent inbound agent labelled `docker`. The `Jenkinsfile` at the repo
root is written for that label.

The agent does **not** need `/var/run/docker.sock`. It talks to the host
Docker engine at `tcp://172.17.0.1:2375` (override `DOCKER_HOST` if yours
is different).

```bash
# From the repo root, with Docker already running:
export DOCKER_HOST=tcp://127.0.0.1:2375   # if the engine is on TCP
docker compose --env-file /path/to/dockerhub.env -f jenkins/docker-compose.yml up -d --build
# open http://localhost:8080  (admin / aura unless you overrode the env)
```

The `--env-file` supplies `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` so
JCasC can create the `dockerhub` credential. Do not commit that file.

The inbound agent fetches its JNLP secret from the controller on boot;
you should not need to paste a secret by hand.

The default password is for a laptop lab only. Do not expose port 8080 to
the internet with these defaults.

The multibranch job `aura` is seeded from `casc.yaml` and points at
`https://github.com/Samer-Gassouma/aura.git`. Green builds on `main` push
`samer2409/aura:<build-number>` and `samer2409/aura:latest`.
