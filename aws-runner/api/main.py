from __future__ import annotations
import os, json, uuid
from typing import Any, Dict
from datetime import datetime, timezone

import boto3
from fastapi import FastAPI, Body, HTTPException
from pydantic import BaseModel


def _env(name: str, default: str | None = None, required: bool = False) -> str:
	val = os.getenv(name, default)
	if required and not (val and str(val).strip()):
		raise RuntimeError(f"Missing required env: {name}")
	return val

def _now_iso() -> str:
	return datetime.now(timezone.utc).isoformat()


AWS_REGION = _env("AWS_REGION", "eu-west-3")
S3_BUCKET  = _env("S3_BUCKET", required=True)
S3_PREFIX  = _env("S3_PREFIX", "aws-runner")
RUNS_PREFIX = _env("RUNS_PREFIX", "runs")
SQS_QUEUE_URL = os.getenv("SQS_QUEUE_URL", "")
SQS_QUEUE_NAME = os.getenv("SQS_QUEUE_NAME", "")
API_BASE_URL = os.getenv("API_BASE_URL", "")

s3 = boto3.client("s3", region_name=AWS_REGION)
sqs = boto3.client("sqs", region_name=AWS_REGION)
if not SQS_QUEUE_URL and SQS_QUEUE_NAME:
	SQS_QUEUE_URL = sqs.get_queue_url(QueueName=SQS_QUEUE_NAME)["QueueUrl"]
if not SQS_QUEUE_URL:
	raise RuntimeError("Set SQS_QUEUE_URL or SQS_QUEUE_NAME")

app = FastAPI(title="aws-runner control plane", version="0.1.0")


class RunResponse(BaseModel):
	run_id: str
	status: str
	spec_key: str
	status_key: str
	queue_url: str
	status_url: str | None = None


@app.get("/healthz")
def health():
	return {"ok": True, "region": AWS_REGION, "bucket": S3_BUCKET, "prefix": S3_PREFIX}


@app.post("/run", response_model=RunResponse)
def submit_run(job: Dict[str, Any] = Body(..., description="Opaque JobSpec passed through to runner")):
	"""
	Pipeline:
	  1) Persist JobSpec under s3://$S3_BUCKET/$S3_PREFIX/$RUNS_PREFIX/<run_id>/job_spec.json
	  2) Persist status.json (queued)
	  3) Push SQS message with {run_id,spec_key,status_key,bucket,prefix}
	"""
	run_id = uuid.uuid4().hex
	run_root = f"{S3_PREFIX}/{RUNS_PREFIX}/{run_id}"
	spec_key = f"{run_root}/job_spec.json"
	status_key = f"{run_root}/status.json"

	# Defaults for convenience
	job.setdefault("workdir", "/workspace")
	job.setdefault("language", "python")
	# If the spec declares outputs, leave as-is; otherwise agent/runner won't zip anything.

	# 1) write spec
	s3.put_object(
		Bucket=S3_BUCKET,
		Key=spec_key,
		Body=json.dumps(job, ensure_ascii=False, indent=2).encode("utf-8"),
		ContentType="application/json",
	)
	# 2) queued status
	queued = {
		"run_id": run_id,
		"status": "queued",
		"bucket": S3_BUCKET,
		"prefix": S3_PREFIX,
		"spec_key": spec_key,
		"queued_at": _now_iso(),
	}
	s3.put_object(
		Bucket=S3_BUCKET,
		Key=status_key,
		Body=json.dumps(queued, ensure_ascii=False, sort_keys=True).encode("utf-8"),
		ContentType="application/json",
	)
	# 3) enqueue
	body = json.dumps({
		"run_id": run_id,
		"bucket": S3_BUCKET,
		"prefix": S3_PREFIX,
		"spec_key": spec_key,
		"status_key": status_key,
	}, ensure_ascii=False)
	sqs.send_message(QueueUrl=SQS_QUEUE_URL, MessageBody=body)

	status_url = f"{API_BASE_URL}/runs/{run_id}" if API_BASE_URL else None
	return RunResponse(
		run_id=run_id,
		status="queued",
		spec_key=spec_key,
		status_key=status_key,
		queue_url=SQS_QUEUE_URL,
		status_url=status_url,
	)


@app.get("/runs/{run_id}")
def get_run(run_id: str):
	key = f"{S3_PREFIX}/{RUNS_PREFIX}/{run_id}/status.json"
	try:
		obj = s3.get_object(Bucket=S3_BUCKET, Key=key)
		data = json.loads(obj["Body"].read().decode("utf-8"))
	except s3.exceptions.NoSuchKey:  # type: ignore[attr-defined]
		raise HTTPException(status_code=404, detail="run not found")
	return data