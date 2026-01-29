terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile
}

# -----------------------
# S3: bucket + sécurité
# -----------------------
resource "aws_s3_bucket" "runner" {
  bucket = var.s3_bucket
}

resource "aws_s3_bucket_versioning" "runner" {
  bucket = aws_s3_bucket.runner.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "runner" {
  bucket = aws_s3_bucket.runner.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "runner" {
  bucket                  = aws_s3_bucket.runner.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# -------------------------------------
# SQS: file d’attente pour les jobs
# -------------------------------------
resource "aws_sqs_queue" "jobs" {
  name                       = var.sqs_queue_name
  visibility_timeout_seconds = var.agent_visibility_timeout_s
  message_retention_seconds  = 1209600 # 14j
}

# -------------------------------------
# IAM: rôle EC2 + instance profile
# -------------------------------------
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "runner" {
  name               = var.ec2_instance_role_name
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "runner" {
  name = var.ec2_instance_profile_name
  role = aws_iam_role.runner.name
}

# Politique S3: accès restreint au prefix
data "aws_iam_policy_document" "s3_policy" {
  statement {
    sid     = "S3ReadWriteRunnerPrefix"
    actions = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]
    resources = [
      aws_s3_bucket.runner.arn,
      "${aws_s3_bucket.runner.arn}/${var.s3_prefix}/*",
    ]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["${var.s3_prefix}/*"]
    }
  }
}

resource "aws_iam_policy" "s3_runner" {
  name   = "${var.name}-s3-runner"
  policy = data.aws_iam_policy_document.s3_policy.json
}

# Politique SQS: queue unique
data "aws_iam_policy_document" "sqs_policy" {
  statement {
    sid     = "SQSPermissions"
    actions = [
      "sqs:ReceiveMessage",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:ChangeMessageVisibility",
    ]
    resources = [aws_sqs_queue.jobs.arn]
  }
}

resource "aws_iam_policy" "sqs_runner" {
  name   = "${var.name}-sqs-runner"
  policy = data.aws_iam_policy_document.sqs_policy.json
}

# (Optionnel) CloudWatch Logs
data "aws_iam_policy_document" "logs_policy" {
  statement {
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
      "logs:DescribeLogStreams",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "logs_runner" {
  name   = "${var.name}-logs-runner"
  policy = data.aws_iam_policy_document.logs_policy.json
}

resource "aws_iam_role_policy_attachment" "attach_s3" {
  role       = aws_iam_role.runner.name
  policy_arn = aws_iam_policy.s3_runner.arn
}

resource "aws_iam_role_policy_attachment" "attach_sqs" {
  role       = aws_iam_role.runner.name
  policy_arn = aws_iam_policy.sqs_runner.arn
}

resource "aws_iam_role_policy_attachment" "attach_logs" {
  role       = aws_iam_role.runner.name
  policy_arn = aws_iam_policy.logs_runner.arn
}

# -------------------------------------
# Réseau: SG basique (egress-only + SSH opt.)
# -------------------------------------
resource "aws_security_group" "agent" {
  name        = "${var.name}-agent-sg"
  description = "Egress-only for aws-runner agent"
  vpc_id      = var.vpc_id

  egress {
    description = "All egress"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  dynamic "inress" {
    for_each = []
    content {}
  }

  dynamic "ingress" {
    for_each = var.enable_ssh ? [1] : []
    content {
      description = "SSH"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = var.ssh_cidrs
    }
  }
}

# -------------------------------------
# EC2 Agent (optionnel)
# -------------------------------------
locals {
  user_data = <<-EOT
    #!/usr/bin/env bash
    set -euo pipefail
    apt-get update -y
    apt-get install -y python3 python3-venv python3-pip unzip awscli
    mkdir -p /opt/aws-runner
    cd /opt/aws-runner

    # Export pour le process agent
    echo 'export AWS_REGION=${var.aws_region}' > /etc/profile.d/aws-runner.sh
    echo 'export S3_BUCKET=${aws_s3_bucket.runner.bucket}' >> /etc/profile.d/aws-runner.sh
    echo 'export S3_PREFIX=${var.s3_prefix}' >> /etc/profile.d/aws-runner.sh
    echo 'export SQS_QUEUE_URL=${aws_sqs_queue.jobs.id}' >> /etc/profile.d/aws-runner.sh
    source /etc/profile.d/aws-runner.sh

    # Récupère le runner.zip (uploadé via `make package`)
    aws s3 cp s3://${aws_s3_bucket.runner.bucket}/${var.s3_prefix}/runner/runner.zip /opt/aws-runner/runner.zip || true
    if [ -f runner.zip ]; then
      unzip -o runner.zip -d /opt/aws-runner
    fi

    python3 -m pip install -r /opt/aws-runner/runner/requirements.txt || true

    # Service systemd simple
    cat >/etc/systemd/system/aws-runner-agent.service <<'UNIT'
    [Unit]
    Description=aws-runner agent (SQS consumer)
    After=network-online.target

    [Service]
    WorkingDirectory=/opt/aws-runner
    Environment=AWS_REGION=${var.aws_region}
    Environment=S3_BUCKET=${aws_s3_bucket.runner.bucket}
    Environment=S3_PREFIX=${var.s3_prefix}
    Environment=SQS_QUEUE_URL=${aws_sqs_queue.jobs.id}
    ExecStart=/usr/bin/python3 -m runner.agent
    Restart=always
    RestartSec=5

    [Install]
    WantedBy=multi-user.target
    UNIT

    systemctl daemon-reload
    systemctl enable --now aws-runner-agent.service
  EOT
}

resource "aws_instance" "agent" {
  count                       = var.create_agent ? 1 : 0
  ami                         = var.ec2_ami_id
  instance_type               = var.ec2_instance_type
  subnet_id                   = var.ec2_subnet_id
  vpc_security_group_ids      = [aws_security_group.agent.id]
  iam_instance_profile        = aws_iam_instance_profile.runner.name
  key_name                    = var.ec2_key_name != "" ? var.ec2_key_name : null
  associate_public_ip_address = var.associate_public_ip

  user_data = local.user_data

  tags = { Name = "${var.name}-agent" }
}

# ---------------------------
# Génération du config.env
# ---------------------------
resource "local_file" "config_env" {
  filename = "${path.module}/../config.env"
  content  = <<-EOT
    # === Generated by Terraform ===
    AWS_REGION="${var.aws_region}"
    AWS_PROFILE="${var.aws_profile}"

    S3_BUCKET="${aws_s3_bucket.runner.bucket}"
    S3_PREFIX="${var.s3_prefix}"

    # Paths (fixes côté app)
    LAYERS_PREFIX="layers"
    RUNNER_PREFIX="runner"
    JOBS_PREFIX="jobs"

    # SQS (pour API/agent)
    SQS_QUEUE_URL="${aws_sqs_queue.jobs.id}"

    # === EC2 defaults ===
    EC2_AMI_ID="${var.ec2_ami_id}"
    EC2_INSTANCE_TYPE="${var.ec2_instance_type}"
    EC2_KEY_NAME="${var.ec2_key_name}"
    EC2_SUBNET_ID="${var.ec2_subnet_id}"
    EC2_SECURITY_GROUP="${aws_security_group.agent.id}"

    EC2_INSTANCE_PROFILE_NAME="${aws_iam_instance_profile.runner.name}"

    # === Runner defaults ===
    PYTHON_VERSION="3.11"
    NODE_VERSION="20"
    GO_VERSION="1.22"
  EOT
}

# ---------------------------
# Variables
# ---------------------------
variable "name" {
  description = "Prefix de nommage des ressources"
  type        = string
  default     = "aws-runner"
}

variable "aws_region" {
  type        = string
  default     = "eu-west-3"
}

variable "aws_profile" {
  type        = string
  default     = "default"
}

variable "s3_bucket" {
  description = "Nom du bucket S3 (doit être globalement unique)"
  type        = string
}

variable "s3_prefix" {
  description = "Préfixe racine dans le bucket"
  type        = string
  default     = "aws-runner"
}

variable "sqs_queue_name" {
  type        = string
  default     = "aws-runner-jobs"
}

variable "agent_visibility_timeout_s" {
  type        = number
  default     = 300
}

variable "vpc_id" {
  description = "VPC pour le SG/EC2"
  type        = string
}

variable "enable_ssh" {
  type    = bool
  default = false
}

variable "ssh_cidrs" {
  type    = list(string)
  default = ["0.0.0.0/0"]
}

variable "ec2_instance_role_name" {
  type    = string
  default = "aws-runner-ec2-role"
}

variable "ec2_instance_profile_name" {
  type    = string
  default = "aws-runner-instance-profile"
}

variable "ec2_ami_id" {
  type        = string
  description = "AMI Ubuntu 22.04 dans la région"
}

variable "ec2_instance_type" {
  type    = string
  default = "t3.large"
}

variable "ec2_key_name" {
  type    = string
  default = "" # facultatif
}

variable "ec2_subnet_id" {
  type = string
}

variable "associate_public_ip" {
  type    = bool
  default = true
}

variable "create_agent" {
  type    = bool
  default = false
}

# ---------------------------
# Outputs utiles
# ---------------------------
output "s3_bucket" {
  value = aws_s3_bucket.runner.bucket
}

output "s3_prefix" {
  value = var.s3_prefix
}

output "sqs_queue_url" {
  value = aws_sqs_queue.jobs.id
}

output "instance_profile_name" {
  value = aws_iam_instance_profile.runner.name
}

output "agent_instance_id" {
  value       = try(aws_instance.agent[0].id, null)
  description = "ID de l'agent EC2 si create_agent=true"
}
