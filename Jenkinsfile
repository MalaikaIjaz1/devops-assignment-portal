pipeline {
    agent { label 'fa22-bsc-014-linux' }

    // Automatic triggering uses SCM polling (job Build Triggers -> Poll SCM,
    // schedule "H/5 * * * *"); this Jenkins version no longer accepts pollSCM
    // inside the declarative options block.
    options {
        buildDiscarder(logRotator(numToKeepStr: '30'))
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git log -1 --pretty=format:"Checked out commit %h - %s%n"'
            }
        }

        stage('Environment Check') {
            steps {
                sh '''
                    echo "Job name     : ${JOB_NAME}"
                    echo "Build number : ${BUILD_NUMBER}"
                    echo "Agent name   : ${NODE_NAME}"
                    echo "Workspace    : ${WORKSPACE}"
                '''
            }
        }

        stage('Install Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/python -m pip install --upgrade pip
                    .venv/bin/pip install -r requirements.txt
                '''
            }
        }

        stage('Test') {
            steps {
                catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') {
                    sh '''
                        set +e
                        .venv/bin/python -m pytest -v --junitxml=test-results.xml
                        echo $? > pytest-exit-code.txt
                        cat pytest-exit-code.txt
                        exit "$(cat pytest-exit-code.txt)"
                    '''
                }
            }
        }

        stage('Generate Report') {
            steps {
                sh '.venv/bin/python scripts/generate_report.py'
            }
        }

        stage('Archive Artifacts') {
            steps {
                archiveArtifacts artifacts: 'test-report.json,test-results.xml', allowEmptyArchive: true
            }
        }

        stage('Send Report') {
            steps {
                sh '.venv/bin/python scripts/send_report.py'
            }
        }
    }

    post {
        always {
            echo "Build ${BUILD_NUMBER} of ${JOB_NAME} finished with status ${currentBuild.currentResult} on agent ${NODE_NAME}."
        }
        success {
            echo 'Pipeline completed successfully and the report was delivered.'
        }
        failure {
            echo 'Pipeline FAILED - the report was still generated, archived and sent to the receiver.'
        }
    }
}
