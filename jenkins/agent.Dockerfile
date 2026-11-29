# Inbound agent with Docker CLI, Compose, Python, and Trivy.
# Talks to the host engine via DOCKER_HOST (no docker.sock required).
FROM jenkins/inbound-agent:latest-jdk21

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl git python3 python3-venv python3-pip python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Docker CLI (static) + Compose v2 plugin — the build itself runs on the host engine.
ARG DOCKER_CLI_VERSION=26.1.4
RUN curl -fsSL "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_CLI_VERSION}.tgz" \
      | tar -xz -C /tmp \
    && mv /tmp/docker/docker /usr/local/bin/docker \
    && rm -rf /tmp/docker \
    && mkdir -p /usr/libexec/docker/cli-plugins \
    && curl -fsSL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-x86_64" \
         -o /usr/libexec/docker/cli-plugins/docker-compose \
    && chmod +x /usr/local/bin/docker /usr/libexec/docker/cli-plugins/docker-compose \
    && ln -sf /usr/libexec/docker/cli-plugins/docker-compose /usr/local/bin/docker-compose

# Trivy for the image-scan stage
ARG TRIVY_VERSION=0.76.2
RUN curl -fsSL "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" \
      | tar -xz -C /usr/local/bin trivy

COPY agent-entrypoint.sh /usr/local/bin/agent-entrypoint.sh
RUN chmod +x /usr/local/bin/agent-entrypoint.sh

USER jenkins
ENTRYPOINT ["/usr/local/bin/agent-entrypoint.sh"]
