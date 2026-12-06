variable "name" {
  description = "Name prefix and cluster name, for example docutrust-prod."
  type        = string
}

variable "region" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  description = "Subnets for the tasks."
  type        = list(string)
}

variable "alb_security_group_id" {
  type = string
}

variable "web_target_group_arn" {
  type = string
}

variable "api_target_group_arn" {
  type = string
}

variable "load_balancer_ready" {
  description = "Listener and rule ARNs; services are created after them."
  type        = list(string)
}

variable "image_repositories" {
  description = "Map with api and web repository URLs."
  type        = map(string)
}

variable "image_tag" {
  description = "Tag in the first task definition. The Deploy workflow replaces it with the commit SHA."
  type        = string
  default     = "bootstrap"
}

variable "cpu_architecture" {
  description = "ARM64 (Graviton, about 20% cheaper) or X86_64. Images must be built for the same one."
  type        = string
  default     = "ARM64"
}

variable "api_cpu" {
  type    = number
  default = 512
}

variable "api_memory" {
  type    = number
  default = 1024
}

variable "web_cpu" {
  type    = number
  default = 256
}

variable "web_memory" {
  type    = number
  default = 512
}

variable "min_tasks" {
  description = "Tasks per service at quiet times."
  type        = number
  default     = 1
}

variable "max_tasks" {
  description = "Most tasks per service under load."
  type        = number
  default     = 2
}

variable "cpu_target_percent" {
  description = "Autoscaling keeps average CPU near this."
  type        = number
  default     = 70
}

variable "secrets" {
  description = "Map of environment variable name to SSM parameter ARN."
  type        = map(string)
}

variable "uploads_bucket_name" {
  type = string
}

variable "uploads_bucket_arn" {
  type = string
}

variable "site_url" {
  description = "Public address, for example https://app.example.com."
  type        = string
}

variable "site_host" {
  description = "Host name people use (domain or the load balancer's name), allowed by Django for /admin."
  type        = string
}

variable "cookie_secure" {
  description = "Secure cookies need HTTPS. False only while the site runs on plain HTTP."
  type        = bool
  default     = true
}

variable "ai_mode" {
  description = "cloud: hosted models answer everything. private: document passages only go to the local model."
  type        = string
  default     = "cloud"
}

variable "ollama_base_url" {
  description = "Optional address of a separate Ollama server (your GPU laptop through a tunnel, for example)."
  type        = string
  default     = ""
}

variable "max_upload_mb" {
  type    = number
  default = 50
}

variable "enable_bedrock" {
  description = "Let the API call Amazon Bedrock models with its task role."
  type        = bool
  default     = false
}

variable "bedrock_model_arns" {
  description = "Models the API may call. Empty means every foundation model and inference profile."
  type        = list(string)
  default     = []
}

variable "api_environment" {
  description = "Extra non-secret settings for the API, for example DOCUTRUST_EMAIL_HOST."
  type        = map(string)
  default     = {}
}

variable "container_insights" {
  description = "Per-task metrics in CloudWatch. Useful, but billed as custom metrics."
  type        = bool
  default     = false
}

variable "log_retention_days" {
  type    = number
  default = 14
}
