// aura. — declarative pipeline
// Checkout → Build & test → Docker image → Trivy → aura. score → Deploy → Health → Push / freeze
// Agents must have the label `docker` and a Docker CLI pointed at the engine (DOCKER_HOST).

pipeline {
  agent { label 'docker' }

  options {
    timestamps()
    ansiColor('xterm')
    timeout(time: 45, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '20'))
    copyArtifactPermission('aura*')
    disableConcurrentBuilds()
  }

  environment {
    APP_NAME        = 'aura-api'
    IMAGE_REPO      = 'samer2409/aura'
    IMAGE_TAG       = "${env.BUILD_NUMBER}"
    LOCAL_IMAGE     = "${APP_NAME}:${IMAGE_TAG}"
    BASELINE        = 'scores/last_release.json'
    REPORTS         = 'reports'
    // AURA_OVERRIDE=1 ships a worse score (manual override).
    // AURA_FREEZE=1 holds the line after a bad runtime signal.
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        sh 'mkdir -p ${REPORTS} scores'
        sh 'git rev-parse --short HEAD | tee ${REPORTS}/revision.txt'
        script {
          if (!fileExists('scores/last_release.json')) {
            for (job in ['aura/main', 'aura']) {
              try {
                copyArtifacts projectName: job, selector: lastSuccessful(), optional: true, filter: 'scores/last_release.json', target: '.', flatten: false
                if (fileExists('scores/last_release.json')) {
                  echo "Copied baseline from ${job}"
                  break
                }
              } catch (Exception e) {
                echo "No artifact from ${job}: ${e.message}"
              }
            }
          }
        }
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
          docker build -t ${LOCAL_IMAGE} -t ${IMAGE_REPO}:${IMAGE_TAG} -t ${IMAGE_REPO}:latest .
          docker image inspect ${LOCAL_IMAGE} --format '{{.Size}}' | tee ${REPORTS}/image_size.txt
        '''
      }
    }

    stage('Trivy scan') {
      steps {
        sh '''
          set -euo pipefail
          if ! command -v trivy >/dev/null 2>&1; then
            echo "ERROR: trivy is required on the docker agent. Refusing to score an empty report as zero vulnerabilities."
            exit 1
          fi
          # Isolate the cache so two builds cannot corrupt the advisory DB.
          export TRIVY_CACHE_DIR="${WORKSPACE}/.trivy-cache-${BUILD_NUMBER}"
          mkdir -p "$TRIVY_CACHE_DIR"
          set +e
          trivy image --format json --output ${REPORTS}/trivy.json --severity CRITICAL,HIGH,MEDIUM,LOW ${LOCAL_IMAGE}
          rc=$?
          set -e
          if [ "$rc" -ne 0 ] || [ ! -s ${REPORTS}/trivy.json ]; then
            echo "ERROR: trivy exited $rc or wrote an empty report. The job fails instead of scoring vulns as 100."
            exit 1
          fi
          python3 -c "import json,sys; json.load(open(sys.argv[1]))" ${REPORTS}/trivy.json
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

    stage('Deploy') {
      when {
        anyOf { branch 'main'; branch 'master' }
      }
      steps {
        sh '''
          set -euo pipefail
          export AURA_IMAGE=${LOCAL_IMAGE}
          docker compose -f docker-compose.yml up -d --build --force-recreate app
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

    stage('Push to registry') {
      when {
        allOf {
          anyOf { branch 'main'; branch 'master' }
          expression { currentBuild.currentResult == null || currentBuild.currentResult == 'SUCCESS' }
        }
      }
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'DOCKERHUB_USERNAME', passwordVariable: 'DOCKERHUB_TOKEN')]) {
          sh '''
            set -euo pipefail
            echo "$DOCKERHUB_TOKEN" | docker login -u "$DOCKERHUB_USERNAME" --password-stdin
            docker tag ${LOCAL_IMAGE} ${IMAGE_REPO}:${IMAGE_TAG}
            docker tag ${LOCAL_IMAGE} ${IMAGE_REPO}:latest
            docker push ${IMAGE_REPO}:${IMAGE_TAG}
            docker push ${IMAGE_REPO}:latest
            docker logout
          '''
        }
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
      echo 'aura. freeze: this build does not become the last ship. Baseline is left unchanged. Image is not pushed.'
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
