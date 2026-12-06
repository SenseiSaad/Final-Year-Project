# ---- Where and what ----------------------------------------------------------------------------

variable "aws_region" {
  description = "AWS region. Put the Neon database in the same region (Neon has aws-ap-southeast-1, Singapore)."
  type        = string
  default     = "ap-southeast-1"
}

variable "project" {
  description = "Prefix for every resource. Must match the bootstrap stack."
  type        = string
  default     = "docutrust"
}

variable "environment" {
  description = "Environment name, part of every resource name (docutrust-prod-...)."
  type        = string
  default     = "prod"
}

variable "github_repository" {
  description = "Recorded as a tag so every resource points back to its code."
  type        = string
  default     = "SenseiSaad/Final-Year-Project"
}

# ---- Network and address -----------------------------------------------------------------------

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "domain_name" {
  description = "Site address, for example app.example.com. Empty: HTTP only on the load balancer's AWS name."
  type        = string
  default     = ""
}

variable "hosted_zone_name" {
  description = "Route 53 zone that holds domain_name, for example example.com. Empty: same as domain_name."
  type        = string
  default     = ""
}

variable "create_hosted_zone" {
  description = "Create the Route 53 zone here (then point your registrar's name servers at it)."
  type        = bool
  default     = false
}

variable "admin_allowed_cidrs" {
  description = "Who may open /admin, for example [\"203.0.113.7/32\"]. 0.0.0.0/0 means everyone."
  type        = list(string)
  default     = ["0.0.0.0/0"]

  validation {
    condition     = length(var.admin_allowed_cidrs) >= 1 && length(var.admin_allowed_cidrs) <= 3
    error_message = "Give 1 to 3 address ranges (a load balancer rule allows 5 conditions in total)."
  }
}

# ---- Capacity -----------------------------------------------------------------------------------

variable "cpu_architecture" {
  description = "ARM64 (Graviton) or X86_64. The Deploy workflow builds images for ARM64."
  type        = string
  default     = "ARM64"

  validation {
    condition     = contains(["ARM64", "X86_64"], var.cpu_architecture)
    error_message = "Use ARM64 or X86_64."
  }
}

variable "api_cpu" {
  description = "API task CPU units (1024 = 1 vCPU)."
  type        = number
  default     = 512
}

variable "api_memory" {
  description = "API task memory in MiB."
  type        = number
  default     = 1024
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
  description = "Tasks per service when quiet."
  type        = number
  default     = 1
}

variable "max_tasks" {
  description = "Tasks per service under load (CPU autoscaling)."
  type        = number
  default     = 2
}

# ---- App settings -------------------------------------------------------------------------------

variable "ai_mode" {
  description = "cloud: Gemini/Bedrock answer everything. private: document passages only go to the local model."
  type        = string
  default     = "cloud"

  validation {
    condition     = contains(["cloud", "private"], var.ai_mode)
    error_message = "Use cloud or private."
  }
}

variable "ollama_base_url" {
  description = "Optional separate Ollama server for the local model (for example your GPU laptop behind a tunnel)."
  type        = string
  default     = ""
}

variable "enable_bedrock" {
  description = "Allow the API to call Amazon Bedrock with its IAM role (request model access in the console first)."
  type        = bool
  default     = false
}

variable "max_upload_mb" {
  description = "Largest file people can upload."
  type        = number
  default     = 50
}

variable "extra_secrets" {
  description = "More secrets you fill with scripts/aws/set-secrets.sh, e.g. [\"DOCUTRUST_EMAIL_PASSWORD\", \"DOCUTRUST_GCAL_CLIENT_SECRET\", \"DOCUTRUST_GCAL_REFRESH_TOKEN\"]."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for name in var.extra_secrets : can(regex("^[A-Z][A-Z0-9_]+$", name))])
    error_message = "Use environment variable names in capitals, for example DOCUTRUST_EMAIL_PASSWORD."
  }
}

variable "api_environment" {
  description = "Extra non-secret API settings, for example { DOCUTRUST_EMAIL_HOST = \"smtp.example.com\" }."
  type        = map(string)
  default     = {}
}

# ---- Operations ---------------------------------------------------------------------------------

variable "alert_email" {
  description = "Alarms and budget warnings go here. Empty: no email alerts and no budget."
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  description = "Monthly cost limit for budget warnings (50%, 80%, 100%, and forecast over 100%)."
  type        = number
  default     = 60
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "enable_flow_logs" {
  description = "Log refused network connections (costs a little per GB)."
  type        = bool
  default     = false
}

variable "container_insights" {
  description = "Per-task CloudWatch metrics (billed as custom metrics)."
  type        = bool
  default     = false
}

variable "force_destroy_data" {
  description = "Let terraform destroy delete the upload bucket and image repositories even when not empty."
  type        = bool
  default     = false
}
