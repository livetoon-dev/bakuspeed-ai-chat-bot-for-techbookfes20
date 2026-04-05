output "app_url" {
  description = "Public application URL"
  value       = "https://${var.hostname}"
}

output "alb_dns_name" {
  description = "AWS-managed DNS name for the ALB"
  value       = aws_lb.app.dns_name
}

output "ecr_repository_url" {
  description = "ECR repository URL to push the app image to"
  value       = aws_ecr_repository.app.repository_url
}

output "database_url_secret_arn" {
  description = "Secrets Manager ARN containing the database connection string"
  value       = aws_secretsmanager_secret.database_url.arn
}

output "openai_api_key_secret_arn" {
  description = "Secrets Manager ARN containing the OpenAI-compatible API key"
  value       = aws_secretsmanager_secret.openai_api_key.arn
}

output "acm_validation_records" {
  description = "Create these DNS records in Cloudflare before certificate validation can complete"
  value = [
    for option in aws_acm_certificate.alb.domain_validation_options : {
      name  = option.resource_record_name
      type  = option.resource_record_type
      value = option.resource_record_value
    }
  ]
}
