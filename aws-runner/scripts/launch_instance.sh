#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


JOB_SPEC_LOCAL=${1:-}
if [[ -z "$JOB_SPEC_LOCAL" ]]; then
echo "Usage: $0 <path-to-job-spec.json>" >&2
exit 1
fi


: "${AWS_REGION:?Need AWS_REGION}"
: "${S3_BUCKET:?Need S3_BUCKET}"
: "${S3_PREFIX:?Need S3_PREFIX}"
: "${EC2_AMI_ID:?Need EC2_AMI_ID}"
: "${EC2_INSTANCE_TYPE:?Need EC2_INSTANCE_TYPE}"
: "${EC2_INSTANCE_PROFILE_NAME:?Need EC2_INSTANCE_PROFILE_NAME}"


# Upload job spec to S3
JOB_KEY="$S3_PREFIX/jobs/$(date +%s)-$RANDOM.json"
aws s3 cp --region "$AWS_REGION" "$JOB_SPEC_LOCAL" s3://$S3_BUCKET/$JOB_KEY


echo "[launch] job spec uploaded: s3://$S3_BUCKET/$JOB_KEY"


# Cloud-init: install Python & deps, fetch runner.zip via boto3 (no awscli needed at runtime)
read -r -d '' USERDATA <<EOF
#cloud-config
runcmd:
- apt-get update -y
- apt-get install -y python3 python3-venv python3-pip unzip
- python3 -m pip install --no-cache-dir boto3 botocore
- python3 - <<'PY'
import os,sys
import boto3
s3=boto3.client('s3',region_name='${AWS_REGION}')
bucket='${S3_BUCKET}'
runner_key='${S3_PREFIX}/runner/runner.zip'
job_key='${JOB_KEY}'
s3.download_file(bucket, runner_key, '/opt/runner.zip')
s3.download_file(bucket, job_key, '/opt/job_spec.json')
print('[bootstrap] downloaded runner & job spec')
PY
- cd /opt && unzip -o runner.zip && python3 runner/runner.py --job /opt/job_spec.json --bucket ${S3_BUCKET} --prefix ${S3_PREFIX}
EOF


# Build run-instances args
ARGS=(
--image-id "$EC2_AMI_ID"
--instance-type "$EC2_INSTANCE_TYPE"
--iam-instance-profile Name="$EC2_INSTANCE_PROFILE_NAME"
--region "$AWS_REGION"
--user-data "$USERDATA"
)


[[ -n "${EC2_SUBNET_ID:-}" ]] && ARGS+=(--subnet-id "$EC2_SUBNET_ID")
[[ -n "${EC2_SECURITY_GROUP:-}" ]] && ARGS+=(--security-group-ids "$EC2_SECURITY_GROUP")
[[ -n "${EC2_KEY_NAME:-}" ]] && ARGS+=(--key-name "$EC2_KEY_NAME")


RES=$(aws ec2 run-instances "${ARGS[@]}")
INSTANCE_ID=$(echo "$RES" | jq -r .Instances[0].InstanceId)


echo "[launch] Instance: $INSTANCE_ID"
echo "$INSTANCE_ID" > build/last_instance_id