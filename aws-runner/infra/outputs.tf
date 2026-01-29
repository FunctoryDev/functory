output "s3_bucket"        { value = aws_s3_bucket.runner.bucket }
output "s3_prefix"        { value = var.s3_prefix }
output "sqs_queue_url"    { value = aws_sqs_queue.jobs.id }
output "iam_role_name"    { value = aws_iam_role.runner.name }
output "instance_profile" { value = aws_iam_instance_profile.runner.name }
output "agent_instance_id" {
  value       = try(aws_instance.agent[0].id, null)
  description = "EC2 agent instance id (if create_agent=true)"
}
