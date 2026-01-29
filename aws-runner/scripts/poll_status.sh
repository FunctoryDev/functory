#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f "config.env" ]; then
  set -a; source config.env; set +a
fi

: "${AWS_REGION:?AWS_REGION required}"
: "${S3_BUCKET:?S3_BUCKET required}"
: "${S3_PREFIX:?S3_PREFIX required}"
: "${RUNS_PREFIX:=runs}"

RUN_ID="${1:-}"
INTERVAL="${INTERVAL:-2}"
if [ -z "${RUN_ID}" ]; then
  echo "Usage: scripts/poll_status.sh <run_id> [ENV:INTERVAL=2]"
  exit 2
fi

KEY="${S3_PREFIX}/${RUNS_PREFIX}/${RUN_ID}/status.json"
echo "[poll] s3://${S3_BUCKET}/${KEY} (every ${INTERVAL}s)"
while true; do
  set +e
  OUT="$(aws s3 cp "s3://${S3_BUCKET}/${KEY}" - --region "$AWS_REGION" 2>/dev/null)"
  RC=$?
  set -e
  if [ $RC -ne 0 ]; then
    echo "status: (not yet available)"
  else
    STATUS="$(echo "$OUT" | jq -r '.status // "unknown"')"
    echo "$(date -u +%H:%M:%S) status=${STATUS}"
    if [ "$STATUS" = "succeeded" ] || [ "$STATUS" = "failed" ]; then
      echo
      echo "$OUT" | jq .
      exit 0
    fi
  fi
  sleep "$INTERVAL"
done
