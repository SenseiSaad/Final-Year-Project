variable "name" {
  description = "Name prefix, for example docutrust-prod."
  type        = string
}

variable "region" {
  description = "AWS region, used for the S3 endpoint's service name."
  type        = string
}

variable "cidr_block" {
  description = "Address range of the VPC. Each public subnet takes a /24 out of it."
  type        = string
  default     = "10.20.0.0/16"
}

variable "enable_flow_logs" {
  description = "Record refused connections in CloudWatch Logs."
  type        = bool
  default     = false
}

variable "log_retention_days" {
  description = "How long flow logs are kept."
  type        = number
  default     = 14
}
