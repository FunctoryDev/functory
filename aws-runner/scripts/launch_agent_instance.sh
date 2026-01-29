#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source config.env

: "${AWS_REGION:?AWS_REGION required}"
: "${EC2_AMI_ID:?EC2_AMI_ID required}"
: "${EC2_INSTANCE_TYPE:?EC2_INSTANCE_TYPE required}"
: "${EC2_SECURITY_GROUP:?EC2_SECURITY_GROUP required}"
: "${EC2_SUBNET_ID:?EC2_SUBNET_ID required}"
: "${EC2_INSTANCE_PROFILE_NAME:?EC2_INSTANCE_PROFILE_NAME required}"
: "${S3_BUCKET:?S3_BUCKET required}"
: "${S3_PREFIX:?S3_PREFIX required}"

# Resolve SQS URL if not explicitly set
if [ -z "${SQS_QUEUE_URL:-}" ]; then
  : "${SQS_QUEUE_NAME:?SQS_QUEUE_NAME required or set SQS_QUEUE_URL}"
  SQS_QUEUE_URL="$(aws sqs get-queue-url --region "$AWS_REGION" --queue-name "$SQS_QUEUE_NAME" --query 'QueueUrl' --output text)"
fi

USER_DATA="$(mktemp)"
sed -e "s#S3_BUCKET:-CHANGE-ME#S3_BUCKET:-${S3_BUCKET}#g" \
    -e "s#AWS_REGION:-eu-west-3#AWS_REGION:-${AWS_REGION}#g" \
    -e "s#S3_PREFIX:-aws-runner#S3_PREFIX:-${S3_PREFIX}#g" \
    scripts/user_data.sh > "${USER_DATA}"

INSTANCE_ID="$(
aws ec2 run-instances \
  --region "$AWS_REGION" \
  --image-id "$EC2_AMI_ID" \
  --instance-type "$EC2_INSTANCE_TYPE" \
  --iam-instance-profile Name="$EC2_INSTANCE_PROFILE_NAME" \
  --key-name "${EC2_KEY_NAME}" \
  --subnet-id "$EC2_SUBNET_ID" \
  --security-group-ids "$EC2_SECURITY_GROUP" \
  --user-data "file://${USER_DATA}" \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=aws-runner-agent}]" \
  --query 'Instances[0].InstanceId' \
  --output text
)"

rm -f "${USER_DATA}"
echo "Launched Agent instance: ${INSTANCE_ID}"
echo "Use: make terminate INSTANCE_ID=${INSTANCE_ID}"