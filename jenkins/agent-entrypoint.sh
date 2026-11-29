#!/usr/bin/env bash
# Wait for the controller, fetch this node's JNLP secret, then start the agent.
set -euo pipefail

JENKINS_URL="${JENKINS_URL:-http://jenkins:8080}"
AGENT_NAME="${JENKINS_AGENT_NAME:-docker-agent}"
ADMIN_ID="${JENKINS_ADMIN_ID:-admin}"
ADMIN_PASSWORD="${JENKINS_ADMIN_PASSWORD:-aura}"

echo "agent: waiting for Jenkins at ${JENKINS_URL}"
for i in $(seq 1 180); do
  if curl -fsS -u "${ADMIN_ID}:${ADMIN_PASSWORD}" "${JENKINS_URL}/api/json" >/dev/null 2>&1; then
    echo "agent: Jenkins is up (try ${i})"
    break
  fi
  sleep 5
done

SECRET=""
echo "agent: waiting for node '${AGENT_NAME}' and its JNLP secret"
for i in $(seq 1 60); do
  JNLP="$(curl -fsS -u "${ADMIN_ID}:${ADMIN_PASSWORD}" \
    "${JENKINS_URL}/computer/${AGENT_NAME}/jenkins-agent.jnlp" 2>/dev/null || true)"
  if printf '%s' "${JNLP}" | grep -q '<argument>'; then
    SECRET="$(printf '%s' "${JNLP}" | python3 -c '
import sys, xml.etree.ElementTree as ET
root = ET.parse(sys.stdin)
args = [a.text or "" for a in root.iter("argument")]
print(args[0] if args else "")
')"
  fi
  if [ -n "${SECRET}" ]; then
    echo "agent: secret acquired (try ${i})"
    break
  fi
  sleep 5
done

if [ -z "${SECRET}" ]; then
  echo "agent: could not obtain JNLP secret from ${JENKINS_URL}/computer/${AGENT_NAME}/jenkins-agent.jnlp" >&2
  exit 1
fi

export JENKINS_SECRET="${SECRET}"
unset ADMIN_PASSWORD
exec /usr/local/bin/jenkins-agent
