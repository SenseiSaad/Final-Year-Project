output "site_url" {
  description = "Open this in a browser once the Deploy workflow has run."
  value       = module.alb.site_url
}

output "load_balancer_dns_name" {
  value = module.alb.dns_name
}

output "name_servers" {
  description = "Only when create_hosted_zone = true: set these at your domain registrar."
  value       = var.create_hosted_zone && local.use_domain ? aws_route53_zone.this[0].name_servers : []
}

output "ecr_repositories" {
  value = module.ecr.repository_urls
}

output "ecs_cluster" {
  value = module.ecs.cluster_name
}

output "ecs_services" {
  value = module.ecs.service_names
}

output "log_groups" {
  value = module.ecs.log_groups
}

output "uploads_bucket" {
  value = module.storage.bucket_name
}

output "secrets_to_set" {
  description = "Fill these once with scripts/aws/set-secrets.sh before the first deploy."
  value       = module.secrets.manual_parameter_names
}

output "dashboard_url" {
  value = module.monitoring.dashboard_url
}

output "github_variables" {
  description = "Run once with the GitHub CLI so the Deploy workflow knows the site's address and names."
  value       = <<-EOT
    gh variable set SITE_URL --body "${module.alb.site_url}"
    gh variable set NAME_PREFIX --body "${local.name}"
  EOT
}
