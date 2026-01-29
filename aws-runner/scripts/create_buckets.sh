#!/usr/bin/env bash
set -euo pipefail


source ./config.env || true


: "${AWS_REGION:?Need AWS_REGION}"
: "${S3_BUCKET:?Need S3_BUCKET}"
: "${S3_PREFIX:?Need S3_PREFIX}"


if aws s3api head-bucket --bucket "$S3_BUCKET" 2>/dev/null; then
echo "[buckets] S3 bucket exists: $S3_BUCKET"
else
echo "[buckets] Creating S3 bucket: s3://$S3_BUCKET (region=$AWS_REGION)"
aws s3api create-bucket \
--bucket "$S3_BUCKET" \
--region "$AWS_REGION" \
--create-bucket-configuration LocationConstraint="$AWS_REGION"
fi


# Create top-level prefixes (no-op if already there)
for p in "$S3_PREFIX/" "$S3_PREFIX/layers/" "$S3_PREFIX/runner/" "$S3_PREFIX/jobs/"; do
aws s3 cp --region "$AWS_REGION" <(echo init) "s3://$S3_BUCKET/$pinit" >/dev/null
aws s3 rm --region "$AWS_REGION" "s3://$S3_BUCKET/${p}init" >/dev/null
echo "[buckets] ensured prefix: s3://$S3_BUCKET/$p"
done