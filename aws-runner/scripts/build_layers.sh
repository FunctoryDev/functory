#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


: "${AWS_REGION:?Need AWS_REGION}"


mkdir -p build/layers


# Base OS utilities
( cd layers/base && docker build -t functory/base:latest . )


echo "[build] Python ${PYTHON_VERSION} layer"
( cd layers/python/${PYTHON_VERSION} && docker build -t functory/python:${PYTHON_VERSION}-deps . )


# Optional examples (comment out if not needed)
if [[ -d layers/node/${NODE_VERSION} ]]; then
echo "[build] Node ${NODE_VERSION} layer"
( cd layers/node/${NODE_VERSION} && docker build -t functory/node:${NODE_VERSION}-deps . )
fi
if [[ -d layers/go/${GO_VERSION} ]]; then
echo "[build] Go ${GO_VERSION} layer"
( cd layers/go/${GO_VERSION} && docker build -t functory/go:${GO_VERSION}-deps . )
fi


# Export tarballs for S3 (focus on dependency folders only)
# Python: site-packages snapshot
CID=$(docker create functory/python:${PYTHON_VERSION}-deps)
docker cp "$CID":/opt/python${PYTHON_VERSION}/site-packages - | \
tar -C build/layers -xf - || true


tar -C build/layers -czf build/python-${PYTHON_VERSION}-site-packages.tar.gz site-packages
rm -rf build/layers/site-packages || true


echo "[build] Produced: build/python-${PYTHON_VERSION}-site-packages.tar.gz"


# Node example: node_modules snapshot (if produced in Dockerfile)
if docker image inspect functory/node:${NODE_VERSION}-deps >/dev/null 2>&1; then
CIDN=$(docker create functory/node:${NODE_VERSION}-deps)
docker cp "$CIDN":/opt/node_modules build/layers/node_modules || true
tar -C build/layers -czf build/node-${NODE_VERSION}-modules.tar.gz node_modules || true
rm -rf build/layers/node_modules || true
echo "[build] Produced: build/node-${NODE_VERSION}-modules.tar.gz"
fi


# Go example: module cache snapshot (if present)
if docker image inspect functory/go:${GO_VERSION}-deps >/dev/null 2>&1; then
CIDG=$(docker create functory/go:${GO_VERSION}-deps)
docker cp "$CIDG":/go/pkg/mod build/layers/gomodcache || true
tar -C build/layers -czf build/go-${GO_VERSION}-gomodcache.tar.gz gomodcache || true
rm -rf build/layers/gomodcache || true
echo "[build] Produced: build/go-${GO_VERSION}-gomodcache.tar.gz"
fi