# Jenkins Agent image: runs the pipeline stages.
# git is required because the Checkout stage runs here, and Python is required
# by the Install Dependencies / Test / Generate Report / Send Report stages.
FROM jenkins/inbound-agent:latest-jdk21

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

USER jenkins
