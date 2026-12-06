variable "name" {
  description = "Name prefix, for example docutrust-prod. The bucket name adds the account ID to be unique."
  type        = string
}

variable "keep_old_versions_days" {
  description = "Days to keep a file's previous versions after it is replaced or deleted."
  type        = number
  default     = 30
}

variable "force_destroy" {
  description = "Allow terraform destroy to delete the bucket while it still holds files."
  type        = bool
  default     = false
}
