// aura. — declarative pipeline
// Checkout → Build & test → Docker image → Trivy → aura. score → Push → Deploy → Health / freeze
// Agents must have the label `docker` and a working Docker CLI.

pipeline {
  agent { label 'docker' }

  options {
    timestamps()
    ansiColor('xterm')
    timeout(time: 45, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }

  environment {
    APP_NAME        = 'aura-api'
    REGISTRY        = "${env.AURA_REGISTRY ?: 'localhost:5000'}"
    IMAGE_TAG       = "${env.BRANCH_NAME ?: 'main'}-${env.BUILD_NUMBER}"
    IMAGE           = "${REGISTRY}/${APP_NAME}:${IMAGE_TAG}"
    LOCAL_IMAGE     = "${APP_NAME}:${IMAGE_TAG}"
    BASELINE        = 'scores/last_release.json'
    REPORTS         = 'reports'
    // Set AURA_OVERRIDE=1 on a specific build to ship a worse score (manual override).
    // Set AURA_FREEZE=1 to hold the line after a bad runtime signal.
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        sh 'mkdir -p ${REPORTS}'
        sh 'git rev-parse --short HEAD | tee ${REPORTS}/revision.txt'
      }
    }

    stage('Build & test') {
      steps {
        sh '''
          set -euo pipefail
          python3 -m venv .venv
          . .venv/bin/activate
          pip install -U pip
          pip install -r requirements-dev.txt
          pytest --cov=app --cov=scorecard --cov-report=xml:coverage.xml --cov-report=term --junitxml=${REPORTS}/junit.xml
        '''
      }
      post {
        always {
          junit allowEmptyResults: false, testResults: 'reports/junit.xml'
          archiveArtifacts artifacts: 'coverage.xml,reports/junit.xml', allowEmptyArchive: true
        }
      }
    }

    stage('Docker image') {
      steps {
        sh '''
          set -euo pipefail
          docker build -t ${LOCAL_IMAGE} -t ${IMAGE} .
          docker image inspect ${LOCAL_IMAGE} --format '{{.Size}}' | tee ${REPORTS}/image_size.txt
        '''
      }
    }

    stage('Trivy scan') {
      steps {
        sh '''
          set -euo pipefail
          if command -v trivy >/dev/null 2>&1; then
            trivy image --format json --output ${REPORTS}/trivy.json --severity CRITICAL,HIGH,MEDIUM,LOW ${LOCAL_IMAGE} || true
          else
            echo '{"Results":[]}' > ${REPORTS}/trivy.json
            echo "WARN: trivy not installed on this agent; recording an empty report."
          fi
        '''
      }
      post {
        always {
          archiveArtifacts artifacts: 'reports/trivy.json,reports/image_size.txt', allowEmptyArchive: true
        }
      }
    }

    stage('aura. score') {
      steps {
        sh '''
          set -euo pipefail
          . .venv/bin/activate
          set +e
          python scripts/aura_score.py \
            --config aura.config.yml \
            --junit ${REPORTS}/junit.xml \
            --coverage coverage.xml \
            --image-size ${REPORTS}/image_size.txt \
            --trivy ${REPORTS}/trivy.json \
            --baseline ${BASELINE} \
            --out ${REPORTS}/aura_score.json
          rc=$?
          set -e
          cat ${REPORTS}/aura_score.json
          # 0 = pass / first deploy / override, 2 = worse than last ship, 1 = input error
          exit $rc
        '''
      }
      post {
        always {
          archiveArtifacts artifacts: 'reports/aura_score.json', allowEmptyArchive: true
        }
      }
    }

    stage('Push to registry') {
      when {
        allOf {
          anyOf { branch 'main'; branch 'master' }
          expression { return env.AURA_PUSH == '1' }
        }
      }
      steps {
        sh '''
          set -euo pipefail
          echo "Pushing ${IMAGE}"
          docker push ${IMAGE}
        '''
      }
    }

    stage('Deploy') {
      when {
        anyOf { branch 'main'; branch 'master' }
      }
      steps {
        sh '''
          set -euo pipefail
          export AURA_IMAGE=${LOCAL_IMAGE}
          docker compose -f docker-compose.yml up -d --build app
        '''
      }
    }

    stage('Health check') {
      when {
        anyOf { branch 'main'; branch 'master' }
      }
      steps {
        sh 'bash scripts/healthcheck.sh'
      }
    }
  }

  post {
    success {
      sh '''
        set -euo pipefail
        if [ -f reports/aura_score.json ]; then
          . .venv/bin/activate 2>/dev/null || true
          python scripts/aura_score.py \
            --config aura.config.yml \
            --junit ${REPORTS}/junit.xml \
            --coverage coverage.xml \
            --image-size ${REPORTS}/image_size.txt \
            --trivy ${REPORTS}/trivy.json \
            --baseline ${BASELINE} \
            --out ${REPORTS}/aura_score.json \
            --write-baseline || true
          echo "Baseline updated at ${BASELINE} (archive this file on the controller)."
        fi
      '''
      archiveArtifacts artifacts: 'scores/last_release.json', allowEmptyArchive: true
    }
    unsuccessful {
      echo 'aura. freeze: this build does not become the last ship. Baseline is left unchanged.'
      sh '''
        if [ "${AURA_ROLLBACK:-}" = "1" ]; then
          docker compose -f docker-compose.yml ps || true
          echo "Rollback is left to the operator for this course setup (see docs/SCORECARD.md)."
        fi
      '''
    }
    always {
      echo "aura. build ${env.BUILD_NUMBER} finished with status ${currentBuild.currentResult}"
    }
    cleanup {
      sh 'rm -rf .venv || true'
    }
  }
}
