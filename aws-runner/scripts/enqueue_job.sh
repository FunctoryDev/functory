#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

JOB_SPEC_PATH="${1:-${JOB_SPEC:-}}"
if [ -z "${JOB_SPEC_PATH}" ]; then
  echo "Usage: make enqueue JOB_SPEC=examples/job_spec.python.json"
  exit 2
fi
if [ ! -f "$JOB_SPEC_PATH" ]; then
  echo "Job spec not found: $JOB_SPEC_PATH"
  exit 2
fi

source config.env
: "${AWS_REGION:?AWS_REGION required}"
: "${S3_BUCKET:?S3_BUCKET required}"
: "${S3_PREFIX:?S3_PREFIX required}"
: "${RUNS_PREFIX:=runs}"

# Resolve SQS URL if not explicitly set
if [ -z "${SQS_QUEUE_URL:-}" ]; then
  : "${SQS_QUEUE_NAME:?SQS_QUEUE_NAME required or set SQS_QUEUE_URL}"
  SQS_QUEUE_URL="$(aws sqs get-queue-url --region "$AWS_REGION" --queue-name "$SQS_QUEUE_NAME" --query 'QueueUrl' --output text)"
fi

RUN_ID="$(python3 - <<'PY'
import uuid; print(uuid.uuid4().hex)
PY
)"

RUN_ROOT="${S3_PREFIX}/${RUNS_PREFIX}/${RUN_ID}"
SPEC_KEY="${RUN_ROOT}/job_spec.json"
STATUS_KEY="${RUN_ROOT}/status.json"

aws s3 cp "${JOB_SPEC_PATH}" "s3://${S3_BUCKET}/${SPEC_KEY}" --region "$AWS_REGION" --content-type application/json >/dev/null
echo '{"run_id":"'"${RUN_ID}"'","status":"queued","bucket":"'"${S3_BUCKET}"'","prefix":"'"${S3_PREFIX}"'","spec_key":"'"${SPEC_KEY}"'"}' \
| aws s3 cp - "s3://${S3_BUCKET}/${STATUS_KEY}" --region "$AWS_REGION" --content-type application/json >/dev/null

BODY='{"run_id":"'"${RUN_ID}"'","bucket":"'"${S3_BUCKET}"'","prefix":"'"${S3_PREFIX}"'","spec_key":"'"${SPEC_KEY}"'","status_key":"'"${STATUS_KEY}"'"}'
aws sqs send-message --region "$AWS_REGION" --queue-url "$SQS_QUEUE_URL" --message-body "$BODY" >/dev/null

echo "Enqueued run_id=${RUN_ID}"
echo "  spec:   s3://${S3_BUCKET}/${SPEC_KEY}"
echo "  status: s3://${S3_BUCKET}/${STATUS_KEY}"