#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source config.env

: "${AWS_REGION:?AWS_REGION required}"
: "${SQS_QUEUE_NAME:?SQS_QUEUE_NAME required}"
DLQ_NAME="${SQS_DLQ_NAME:-${SQS_QUEUE_NAME}-dlq}"

echo "[sqs] creating DLQ: ${DLQ_NAME}"
DLQ_URL="$(aws sqs create-queue \
  --region "$AWS_REGION" \
  --queue-name "$DLQ_NAME" \
  --attributes MessageRetentionPeriod=1209600 \
  --query 'QueueUrl' --output text)"
DLQ_ARN="$(aws sqs get-queue-attributes \
  --region "$AWS_REGION" \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn \
  --query 'Attributes.QueueArn' --output text)"

REDRIVE_POLICY="$(printf '{"deadLetterTargetArn":"%s","maxReceiveCount":"5"}' "$DLQ_ARN")"
echo "[sqs] creating main queue: ${SQS_QUEUE_NAME}"
QUEUE_URL="$(aws sqs create-queue \
  --region "$AWS_REGION" \
  --queue-name "$SQS_QUEUE_NAME" \
  --attributes "VisibilityTimeout=300,ReceiveMessageWaitTimeSeconds=20,RedrivePolicy=${REDRIVE_POLICY}" \
  --query 'QueueUrl' --output text)"

echo
echo "SQS_QUEUE_URL=${QUEUE_URL}"
echo "SQS_DLQ_URL=${DLQ_URL}"
echo
echo "👉 Add SQS_QUEUE_URL to config.env for convenience."