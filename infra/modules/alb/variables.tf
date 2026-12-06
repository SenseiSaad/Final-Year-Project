variable "name" {
  description = "Name prefix, for example docutrust-prod (at most 28 characters: target groups add -web/-api)."
  type        = string
}

variable "vpc_id" {
  type = string
}

variable "vpc_cidr" {
  description = "The load balancer may only send traffic inside this range."
  type        = string
}

variable "subnet_ids" {
  description = "Public subnets in at least two availability zones."
  type        = list(string)
}

variable "target_ports" {
  description = "Container ports the load balancer forwards to."
  type        = list(number)
  default     = [3000, 8000]
}

variable "domain_name" {
  description = "Site address such as app.example.com. Empty means HTTP only on the load balancer's AWS name."
  type        = string
  default     = ""
}

variable "zone_id" {
  description = "Route 53 hosted zone that holds domain_name. Needed when domain_name is set."
  type        = string
  default     = ""
}

variable "admin_allowed_cidrs" {
  description = "Who may open /admin. At most 3 ranges (load balancer rule limit). 0.0.0.0/0 means everyone."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "deletion_protection" {
  description = "Stop terraform destroy from removing the load balancer."
  type        = bool
  default     = false
}
