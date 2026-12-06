# One-time setup for a fresh AWS account. It creates what the main stack needs before it can run:
# the S3 bucket that stores Terraform state, and the roles GitHub Actions assumes (no stored AWS keys).
# Its own state stays on your machine (terraform.tfstate here, ignored by git). Keep that file safe.

terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
      Stack     = "bootstrap"
    }
  }
}
