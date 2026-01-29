#!/usr/bin/env bash
# Tiny orchestrator to demo the full flow locally:
#  - start API (bg)
#  - start Agent (bg)
#  - enqueue job
#  - poll status
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required for this script"; exit 2
fi

if [ -f "config.env" ]; then
  set -a; source config.env; set +a
fi

: "${API_PORT:=8080}"
: "${AWS_REGION:?AWS_REGION required}"
: "${S3_BUCKET:?S3_BUCKET required}"
: "${S3_PREFIX:?S3_PREFIX required}"
: "${SQS_QUEUE_URL:?SQS_QUEUE_URL required (or fill SQS_QUEUE_NAME then re-run make queue)}"

cleanup() {
  set +e
  if [ -n "${API_PID:-}" ]; then kill $API_PID 2>/dev/null || true; fi
  if [ -n "${AGENT_PID:-}" ]; then kill $AGENT_PID 2>/dev/null || true; fi
}
trap cleanup EXIT

echo "[1/4] starting API on :${API_PORT} ..."
./scripts/run_api.sh >/tmp/smoke-api.log 2>&1 &
API_PID=$!
sleep 2
curl -sf "http://localhost:${API_PORT}/healthz" >/dev/null
echo "  → ok"

echo "[2/4] starting Agent (local, SQS consumer) ..."
AWS_REGION=$AWS_REGION S3_BUCKET=$S3_BUCKET S3_PREFIX=$S3_PREFIX \
SQS_QUEUE_URL=$SQS_QUEUE_URL python3 -m runner.agent >/tmp/smoke-agent.log 2>&1 &
AGENT_PID=$!
sleep 2
kill -0 $AGENT_PID >/dev/null 2>&1 || { echo "Agent failed to start"; exit 1; }
echo "  → ok"

echo "[3/4] enqueue job via API ..."
RUN_JSON="$(curl -s -X POST "http://localhost:${API_PORT}/run" \
  -H 'content-type: application/json' --data-binary @smoke/job_spec.python.json)"
echo "$RUN_JSON" | jq .
RUN_ID="$(echo "$RUN_JSON" | jq -r .run_id)"
echo "RUN_ID=$RUN_ID"

echo "[4/4] polling status ..."
INTERVAL=2 ./scripts/poll_status.sh "$RUN_ID"

echo
echo "Done. Logs:"
echo " - API:   /tmp/smoke-api.log"
echo " - Agent: /tmp/smoke-agent.log"
echo
echo "Artifacts:"
echo " - s3://${S3_BUCKET}/${S3_PREFIX}/runs/${RUN_ID}/status.json"
echo " - s3://${S3_BUCKET}/${S3_PREFIX}/runs/${RUN_ID}/logs.txt"
echo " - outputs under the JobSpec outputs_s3_prefix"
