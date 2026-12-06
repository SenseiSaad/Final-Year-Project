# DocuTrust on AWS: the whole app except the database (Neon) and the optional local model.
#
#   Route 53 -> ALB (ACM HTTPS) -> ECS Fargate "web" (Next.js) -> api.<name>.internal -> ECS Fargate "api" (Django)
#                                                                                         |-> Neon Postgres
#                                                                                         |-> S3 uploads
#                                                                                         '-> Gemini / Bedrock
#
# Secrets: SSM Parameter Store. Images: ECR. Logs, alarms, dashboard: CloudWatch. Deploys: GitHub Actions (OIDC).

locals {
  name       = "${var.project}-${var.environment}"
  use_domain = var.domain_name != ""
  zone_name  = var.hosted_zone_name != "" ? var.hosted_zone_name : var.domain_name
}

# ---- DNS zone (only with a domain) --------------------------------------------------------------

resource "aws_route53_zone" "this" {
  count   = local.use_domain && var.create_hosted_zone ? 1 : 0
  name    = local.zone_name
  comment = "${local.name} site"
}

data "aws_route53_zone" "this" {
  count        = local.use_domain && !var.create_hosted_zone ? 1 : 0
  name         = local.zone_name
  private_zone = false
}

locals {
  zone_id = !local.use_domain ? "" : (
    var.create_hosted_zone ? aws_route53_zone.this[0].zone_id : data.aws_route53_zone.this[0].zone_id
  )
}

# ---- Building blocks ----------------------------------------------------------------------------

module "network" {
  source = "../modules/network"

  name               = local.name
  region             = var.aws_region
  cidr_block         = var.vpc_cidr
  enable_flow_logs   = var.enable_flow_logs
  log_retention_days = var.log_retention_days
}

module "ecr" {
  source = "../modules/ecr"

  name         = local.name
  repositories = ["api", "web"]
  force_delete = var.force_destroy_data
}

module "storage" {
  source = "../modules/storage"

  name          = local.name
  force_destroy = var.force_destroy_data
}

module "secrets" {
  source = "../modules/secrets"

  project     = var.project
  environment = var.environment
  manual_parameters = concat(
    ["DATABASE_URL", "DATABASE_URL_UNPOOLED", "DOCUTRUST_GEMINI_API_KEY"],
    var.extra_secrets,
  )
}

module "alb" {
  source = "../modules/alb"

  name                = local.name
  vpc_id              = module.network.vpc_id
  vpc_cidr            = module.network.vpc_cidr
  subnet_ids          = module.network.public_subnet_ids
  domain_name         = var.domain_name
  zone_id             = local.zone_id
  admin_allowed_cidrs = var.admin_allowed_cidrs
}

module "ecs" {
  source = "../modules/ecs"

  name                  = local.name
  region                = var.aws_region
  vpc_id                = module.network.vpc_id
  subnet_ids            = module.network.public_subnet_ids
  alb_security_group_id = module.alb.security_group_id
  web_target_group_arn  = module.alb.web_target_group_arn
  api_target_group_arn  = module.alb.api_target_group_arn
  load_balancer_ready   = module.alb.listener_ready

  image_repositories = module.ecr.repository_urls
  cpu_architecture   = var.cpu_architecture
  api_cpu            = var.api_cpu
  api_memory         = var.api_memory
  web_cpu            = var.web_cpu
  web_memory         = var.web_memory
  min_tasks          = var.min_tasks
  max_tasks          = var.max_tasks

  secrets             = module.secrets.parameter_arns
  uploads_bucket_name = module.storage.bucket_name
  uploads_bucket_arn  = module.storage.bucket_arn
  site_url            = module.alb.site_url
  site_host           = local.use_domain ? var.domain_name : module.alb.dns_name
  cookie_secure       = module.alb.https
  ai_mode             = var.ai_mode
  ollama_base_url     = var.ollama_base_url
  enable_bedrock      = var.enable_bedrock
  max_upload_mb       = var.max_upload_mb
  api_environment     = var.api_environment
  container_insights  = var.container_insights
  log_retention_days  = var.log_retention_days
}

module "monitoring" {
  source = "../modules/monitoring"

  name                      = local.name
  region                    = var.aws_region
  alert_email               = var.alert_email
  monthly_budget_usd        = var.monthly_budget_usd
  alb_arn_suffix            = module.alb.arn_suffix
  target_group_arn_suffixes = module.alb.target_group_arn_suffixes
  cluster_name              = module.ecs.cluster_name
  service_names             = module.ecs.service_names
}
