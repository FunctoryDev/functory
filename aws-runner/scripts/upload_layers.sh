#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


: "${AWS_REGION:?Need AWS_REGION}"
: "${S3_BUCKET:?Need S3_BUCKET}"
: "${S3_PREFIX:?Need S3_PREFIX}"


mkdir -p build


# Upload Python layer
aws s3 cp --region "$AWS_REGION" \
build/python-${PYTHON_VERSION}-site-packages.tar.gz \
s3://$S3_BUCKET/$S3_PREFIX/layers/python/${PYTHON_VERSION}/latest.tar.gz


echo "[upload] s3://$S3_BUCKET/$S3_PREFIX/layers/python/${PYTHON_VERSION}/latest.tar.gz"


# Optional: Node & Go
if [[ -f build/node-${NODE_VERSION}-modules.tar.gz ]]; then
aws s3 cp --region "$AWS_REGION" \
build/node-${NODE_VERSION}-modules.tar.gz \
s3://$S3_BUCKET/$S3_PREFIX/layers/node/${NODE_VERSION}/latest.tar.gz
fi
if [[ -f build/go-${GO_VERSION}-gomodcache.tar.gz ]]; then
aws s3 cp --region "$AWS_REGION" \
build/go-${GO_VERSION}-gomodcache.tar.gz \
s3://$S3_BUCKET/$S3_PREFIX/layers/go/${GO_VERSION}/latest.tar.gz
fi