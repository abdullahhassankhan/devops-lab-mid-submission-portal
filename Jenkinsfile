
pipeline {
    agent {
        label 'fa23-bai-062-linux'
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        REPORT_RECEIVER_URL = 'http://host.docker.internal:5001/report'
        TEST_EXIT_CODE = '0'
    }

    options {
        timestamps()
        skipDefaultCheckout(true)
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.GIT_BRANCH = sh(
                        script: 'git branch --show-current',
                        returnStdout: true
                    ).trim()
                }
            }
        }

        stage('Environment Check') {
            steps {
                sh '''
                    echo "Job: $JOB_NAME"
                    echo "Build: $BUILD_NUMBER"
                    echo "Agent: $NODE_NAME"
                    echo "Branch: $GIT_BRANCH"
                    echo "Workspace: $WORKSPACE"
                    python3 --version
                    git --version
                '''
            }
        }

        stage('Install Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/python -m pip install --upgrade pip
                    .venv/bin/python -m pip install -r requirements.txt
                '''
            }
        }

        stage('Test') {
            steps {
                script {
                    def result = sh(
                        script: '.venv/bin/python -m pytest -v --junitxml=reports/junit.xml',
                        returnStatus: true
                    )

                    env.TEST_EXIT_CODE = "${result}"
                    echo "Pytest exit code: ${result}"
                }
            }
        }

        stage('Generate Report') {
            steps {
                sh '''
                    .venv/bin/python receiver/send_report.py --generate-only
                '''
            }
        }

        stage('Archive Artifacts') {
            steps {
                archiveArtifacts(
                    artifacts: 'reports/junit.xml,reports/ci-test-report.json',
                    allowEmptyArchive: true
                )
            }
        }

        stage('Send Report') {
            steps {
                withCredentials([
                    string(
                        credentialsId: 'report-receiver-token',
                        variable: 'REPORT_RECEIVER_TOKEN'
                    )
                ]) {
                    sh '''
                        .venv/bin/python receiver/send_report.py --send-only
                    '''
                }

                script {
                    if (env.TEST_EXIT_CODE != '0') {
                        error('Tests failed. Report was sent successfully.')
                    }
                }
            }
        }
    }

    post {
        always {
            echo "Pipeline finished. Test exit code: ${env.TEST_EXIT_CODE}"
        }
    }
}
