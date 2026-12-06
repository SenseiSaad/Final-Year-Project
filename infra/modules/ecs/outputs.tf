output "cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "service_names" {
  value = local.services
}

output "task_families" {
  value = {
    api = aws_ecs_task_definition.api.family
    web = aws_ecs_task_definition.web.family
  }
}

output "log_groups" {
  value = { for key, group in aws_cloudwatch_log_group.service : key => group.name }
}

output "api_internal_url" {
  description = "How the website reaches the API inside the VPC."
  value       = local.api_url
}
