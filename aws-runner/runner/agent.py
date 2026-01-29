
from __future__ import annotations
"""
Long-lived Runner Agent:
 - Long-polls SQS for messages
 - Each message points to a JobSpec in S3 (and a status.json key)
 - Executes `python3 -m runner.runner --job <local_spec> --bucket <bucket> --prefix <prefix>`
 - Streams logs to stdout and uploads logs + final status to S3
"""
import os, sys, json, time, subprocess, shlex, traceback, uuid
from pathlib import Path
import boto3

from .config import cfg
from .s3ops import put_json, download, upload, put_text


def _env(name: str, default: str | None = None, required: bool = False) -> str:
	val = os.getenv(name, default)
	if required and not (val and str(val).strip()):
		raise RuntimeError(f"Missing required env: {name}")
	return val


def _now_iso() -> str:
	from datetime import datetime, timezone
	return datetime.now(timezone.utc).isoformat()


def _safe_json_loads(s: str, fallback: dict | None = None) -> dict:
	try:
		return json.loads(s)
	except Exception:
		return fallback or {}


def main() -> int:
	region = _env("AWS_REGION", cfg.region)
	bucket = _env("S3_BUCKET", cfg.bucket, required=True)
	prefix = _env("S3_PREFIX", cfg.prefix, required=True)
	queue_url = _env("SQS_QUEUE_URL", "")
	queue_name = _env("SQS_QUEUE_NAME", "")
	wait_s = int(_env("AGENT_POLL_WAIT_S", "20") or "20")
	vis_s  = int(_env("AGENT_VISIBILITY_TIMEOUT_S", "300") or "300")

	sqs = boto3.client("sqs", region_name=region)
	if not queue_url:
		if not queue_name:
			raise RuntimeError("Set SQS_QUEUE_URL or SQS_QUEUE_NAME")
		queue_url = sqs.get_queue_url(QueueName=queue_name)["QueueUrl"]

	print(f"[agent] up region={region} bucket={bucket} prefix={prefix} queue={queue_url}", flush=True)
	Path("/opt/aws-runner").mkdir(parents=True, exist_ok=True)

	while True:
		try:
			resp = sqs.receive_message(
				QueueUrl=queue_url,
				MaxNumberOfMessages=1,
				WaitTimeSeconds=wait_s,
				VisibilityTimeout=vis_s,
			)
			msgs = resp.get("Messages") or []
			if not msgs:
				continue

			for m in msgs:
				rcpt = m["ReceiptHandle"]
				body = _safe_json_loads(m.get("Body") or "{}")
				# SNS or nested envelopes? unwrap once if necessary
				if "Message" in body and isinstance(body["Message"], str):
					body = _safe_json_loads(body["Message"], body)

				run_id = body.get("run_id") or str(uuid.uuid4())
				spec_key = body["spec_key"]
				status_key = body.get("status_key") or f"{prefix}/runs/{run_id}/status.json"

				work_tmp = Path(f"/tmp/aws-runner-{run_id}")
				work_tmp.mkdir(parents=True, exist_ok=True)
				local_spec = work_tmp / "job_spec.json"
				log_path   = work_tmp / "logs.txt"

				print(f"[agent] RUN {run_id} ← {spec_key}", flush=True)

				# Update status: running
				try:
					put_json(status_key, {
						"run_id": run_id,
						"status": "running",
						"bucket": bucket,
						"prefix": prefix,
						"spec_key": spec_key,
						"logs_key": f"{prefix}/runs/{run_id}/logs.txt",
						"started_at": _now_iso(),
					})
				} except Exception as e:
					print(f"[agent] warn: failed to write running status: {e}", flush=True)

				# Download spec locally
				try:
					download(spec_key, str(local_spec))
				except Exception as e:
					print(f"[agent] error downloading spec {spec_key}: {e}", flush=True)
					put_json(status_key, {"run_id": run_id, "status": "failed", "error": f"download spec: {e}", "ended_at": _now_iso()})
					# do not delete message → DLQ on retries
					continue

				# Execute runner
				cmd = f"python3 -m runner.runner --job {shlex.quote(str(local_spec))} --bucket {shlex.quote(bucket)} --prefix {shlex.quote(prefix)}"
				print(f"[agent] exec: {cmd}", flush=True)

				with open(log_path, "w", buffering=1) as logf:
					proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
					out_lines = []
					for line in iter(proc.stdout.readline, ""):
						sys.stdout.write(line)
						logf.write(line)
						out_lines.append(line)
					proc.stdout.close()
					rc = proc.wait()

				# Upload logs
				try:
					upload(str(log_path), f"{prefix}/runs/{run_id}/logs.txt", content_type="text/plain")
				except Exception as e:
					print(f"[agent] warn: upload logs failed: {e}", flush=True)

				if rc == 0:
					put_json(status_key, {"run_id": run_id, "status": "succeeded", "ended_at": _now_iso()})
					# ack the message
					sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=rcpt)
					print(f"[agent] DONE {run_id}", flush=True)
				else:
					put_json(status_key, {"run_id": run_id, "status": "failed", "returncode": rc, "ended_at": _now_iso()})
					print(f"[agent] FAIL {run_id} rc={rc}", flush=True)
					# let SQS re-drive (do not delete)

		except KeyboardInterrupt:
			print("[agent] stopping…", flush=True)
			break
		except Exception as e:
			traceback.print_exc()
			time.sleep(2)
	return 0


if __name__ == "__main__":
	sys.exit(main())