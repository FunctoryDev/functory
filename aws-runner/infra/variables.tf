variable "name" { type = string, default = "aws-runner" }

# === Core AWS ===
variable "aws_region"  { type = string, default = "eu-west-3" }
variable "aws_profile" { type = string, default = "default" }

# === S3 & prefixes ===
variable "s3_bucket" { type = string }                 # ex: functory-layers-prod
variable "s3_prefix" { type = string, default = "aws-runner" }

# === SQS ===
variable "sqs_queue_name" { type = string, default = "aws-runner-jobs" }
variable "agent_visibility_timeout_s" { type = number, default = 300 }

# === EC2 ===
variable "ec2_ami_id"           { type = string }      # ex: ami-0c1c30571d2dae5c2
variable "ec2_instance_type"    { type = string, default = "t3.large" }
variable "ec2_key_name"         { type = string, default = "" }
variable "ec2_subnet_id"        { type = string }
variable "vpc_id"               { type = string }
variable "associate_public_ip"  { type = bool,   default = true }

# Security group options
variable "enable_ssh" { type = bool, default = false }
variable "ssh_cidrs"  { type = list(string), default = ["0.0.0.0/0"] }

# IAM names
variable "ec2_instance_profile_name" { type = string, default = "aws-runner-instance-profile" }
variable "ec2_instance_role_name"    { type = string, default = "aws-runner-role" }

# Toggle: créer une instance Agent EC2 ?
variable "create_agent" { type = bool, default = false }
