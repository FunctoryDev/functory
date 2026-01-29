#!/bin/bash
#cloud-config
set -euxo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-venv python3-pip unzip awscli

RUNNER_ROOT="/opt/aws-runner"
mkdir -p "${RUNNER_ROOT}"
cd "${RUNNER_ROOT}"

# Expect env to be passed via EC2 UserData replacements or SSM (fill here as fallback)
AWS_REGION="${AWS_REGION:-eu-west-3}"
S3_BUCKET="${S3_BUCKET:-CHANGE-ME}"
S3_PREFIX="${S3_PREFIX:-aws-runner}"

# Fetch runner.zip (built by `make package`)
aws s3 cp "s3://${S3_BUCKET}/${S3_PREFIX}/runner/runner.zip" runner.zip --region "${AWS_REGION}"
rm -rf runner
mkdir -p runner && unzip -q runner.zip -d runner
python3 -m pip install -r runner/requirements.txt

cat >/etc/systemd/system/aws-runner-agent.service <<'UNIT'
[Unit]
Description=Functory AWS Runner Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
Environment=PYTHONUNBUFFERED=1
WorkingDirectory=/opt/aws-runner/runner
ExecStart=/usr/bin/python3 -m runner.agent
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now aws-runner-agent.service