variable "name" {
  type = string
}

variable "region" {
  type = string
}

variable "alert_email" {
  description = "Where alarms and budget warnings go. Empty means no email and no budget."
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  description = "Monthly spending limit for the budget warnings."
  type        = number
  default     = 60
}

variable "alb_arn_suffix" {
  type = string
}

variable "target_group_arn_suffixes" {
  description = "Map of service name to target group ARN suffix."
  type        = map(string)
}

variable "cluster_name" {
  type = string
}

variable "service_names" {
  description = "Map of label to ECS service name."
  type        = map(string)
}
