#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


: "${AWS_REGION:?Need AWS_REGION}"
: "${S3_BUCKET:?Need S3_BUCKET}"
: "${S3_PREFIX:?Need S3_PREFIX}"


mkdir -p build
(cd runner && zip -r ../build/runner.zip . >/dev/null)


aws s3 cp --region "$AWS_REGION" build/runner.zip \
s3://$S3_BUCKET/$S3_PREFIX/runner/runner.zip


echo "[runner] uploaded to s3://$S3_BUCKET/$S3_PREFIX/runner/runner.zip"