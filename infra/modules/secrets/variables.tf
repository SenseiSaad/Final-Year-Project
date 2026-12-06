variable "project" {
  type = string
}

variable "environment" {
  type = string
}

variable "manual_parameters" {
  description = "Secrets you provide yourself (Neon connection strings, model keys)."
  type        = list(string)
  default     = ["DATABASE_URL", "DATABASE_URL_UNPOOLED", "DOCUTRUST_GEMINI_API_KEY"]
}
