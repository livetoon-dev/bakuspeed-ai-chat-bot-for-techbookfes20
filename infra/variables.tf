variable "aws_region" {
  description = "AWS region to deploy to"
  type        = string
  default     = "ap-northeast-1"
}

variable "project_name" {
  description = "Project identifier used for resource names"
  type        = string
  default     = "bakuspeed-ai-chat-bot"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "prod"
}

variable "hostname" {
  description = "Fully-qualified hostname served by ALB"
  type        = string
  default     = "techbook-fes-26-chatbot.livetoon.net"
}

variable "container_port" {
  description = "Container port exposed by FastAPI"
  type        = number
  default     = 8000
}

variable "ecs_cpu" {
  description = "Fargate task CPU units"
  type        = number
  default     = 256
}

variable "ecs_memory" {
  description = "Fargate task memory in MiB"
  type        = number
  default     = 512
}

variable "desired_count" {
  description = "Desired ECS service count"
  type        = number
  default     = 1
}

variable "database_url" {
  description = "TiDB connection string stored in Secrets Manager"
  type        = string
  sensitive   = true
}

variable "openai_api_key" {
  description = "OpenAI-compatible API key stored in Secrets Manager"
  type        = string
  sensitive   = true
}

variable "openai_base_url" {
  description = "Base URL for the OpenAI-compatible provider"
  type        = string
  default     = "https://api.cerebras.ai/v1"
}

variable "openai_model" {
  description = "Default model name injected into ECS"
  type        = string
  default     = "gpt-oss-120b"
}

variable "alb_idle_timeout_seconds" {
  description = "ALB idle timeout to keep websocket connections open longer"
  type        = number
  default     = 300
}

variable "tags" {
  description = "Additional tags to apply to all resources"
  type        = map(string)
  default     = {}
}
