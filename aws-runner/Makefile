SHELL := /bin/bash

# charge les variables si présent, sans échouer quand il manque
-include config.env

.PHONY: \
	help buckets role layers upload package \
	launch terminate \
	queue api enqueue launch-agent agent-local autoscale \
	smoke

help:
	@echo "Targets:"
	@echo "  buckets      - create S3 bucket(s)"
	@echo "  role         - create IAM role + instance profile"
	@echo "  layers       - docker build language layers"
	@echo "  upload       - upload built layers to S3"
	@echo "  package      - zip runner/ and upload to S3"
	@echo "  launch       - launch EC2 with a job spec"
	@echo "  terminate    - terminate the EC2 instance"
	@echo "  queue        - create or fetch SQS queue"
	@echo "  api          - run the control-plane API locally"
	@echo "  enqueue      - push a JobSpec message to SQS"
	@echo "  launch-agent - launch an EC2 that starts the long-lived Agent"
	@echo "  agent-local  - run the Agent locally (consumes SQS messages)"
	@echo "  autoscale    - attach SQS backlog → ASG scaling policy (stub)"
	@echo "  smoke        - run the local end-to-end smoke test"

buckets:
	./scripts/create_buckets.sh

role:
	./scripts/create_iam_role.sh

layers:
	./scripts/build_layers.sh

upload:
	./scripts/upload_layers.sh

package:
	./scripts/package_runner.sh

launch:
	./scripts/launch_instance.sh $(JOB_SPEC)

terminate:
	./scripts/terminate_instance.sh $(INSTANCE_ID)

# === additions ===

queue:
	./scripts/create_sqs.sh

api:
	./scripts/run_api.sh

enqueue:
	./scripts/enqueue_job.sh $(JOB_SPEC)

launch-agent:
	./scripts/launch_agent_instance.sh

agent-local:
	AWS_REGION=$(AWS_REGION) S3_BUCKET=$(S3_BUCKET) S3_PREFIX=$(S3_PREFIX) \
	SQS_QUEUE_URL=$(SQS_QUEUE_URL) python3 -m runner.agent

autoscale:
	@echo "[info] attach SQS ApproximateNumberOfMessagesVisible → ASG scaling (placeholder)"

smoke:
	@echo "[smoke] running local end-to-end test…"
	./smoke/test_local.sh
