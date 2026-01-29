aws_region  = "eu-west-3"
aws_profile = "default"

s3_bucket = "functory-layers-prod"
s3_prefix = "aws-runner"

sqs_queue_name = "aws-runner-jobs"

ec2_ami_id        = "ami-0c1c30571d2dae5c2"
ec2_instance_type = "t3.large"
ec2_key_name      = "functory-ssh"

# Réseau de ton compte
vpc_id        = "vpc-xxxxxxxx"
ec2_subnet_id = "subnet-xxxxxxxx"

# Optionnels
enable_ssh          = true
ssh_cidrs           = ["YOUR.IP.ADDR.0/24"]
create_agent        = true   # mets à false si tu ne veux pas lancer l'agent
associate_public_ip = true
