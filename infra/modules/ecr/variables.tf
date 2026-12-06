variable "name" {
  description = "Name prefix, for example docutrust-prod. Repositories become <name>-<repository>."
  type        = string
}

variable "repositories" {
  description = "One repository per service."
  type        = list(string)
  default     = ["api", "web"]
}

variable "keep_images" {
  description = "How many images to keep per repository (older ones expire)."
  type        = number
  default     = 20
}

variable "force_delete" {
  description = "Allow terraform destroy to delete repositories that still hold images."
  type        = bool
  default     = false
}
