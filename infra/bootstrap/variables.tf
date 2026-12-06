variable "aws_region" {
  description = "Region for the state bucket. Use the same region as the main stack and the Neon database."
  type        = string
  default     = "ap-southeast-1"
}

variable "project" {
  description = "Short name used as a prefix for every resource. The main stack must use the same value."
  type        = string
  default     = "docutrust"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}$", var.project))
    error_message = "Use 2-19 lowercase letters, digits or dashes, starting with a letter."
  }
}

variable "github_repository" {
  description = "The GitHub repository allowed to assume the roles, as owner/name."
  type        = string
  default     = "SenseiSaad/Final-Year-Project"
}

variable "deploy_environment" {
  description = "GitHub environment whose jobs may deploy the app (build, push, roll out)."
  type        = string
  default     = "production"
}

variable "infra_environment" {
  description = "GitHub environment whose jobs may run terraform apply. Give it required reviewers in GitHub."
  type        = string
  default     = "infra"
}

variable "create_github_oidc_provider" {
  description = "Set to false if this AWS account already has the token.actions.githubusercontent.com provider."
  type        = bool
  default     = true
}
