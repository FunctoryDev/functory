#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


INSTANCE_ID=${1:-}
if [[ -z "$INSTANCE_ID" && -f build/last_instance_id ]]; then
INSTANCE_ID=$(cat build/last_instance_id)
fi
if [[ -z "$INSTANCE_ID" ]]; then
echo "Usage: $0 <instance-id>" >&2
exit 1
fi


aws ec2 terminate-instances --instance-ids "$INSTANCE_ID" --region "$AWS_REGION"
echo "[terminate] Requested termination for $INSTANCE_ID"