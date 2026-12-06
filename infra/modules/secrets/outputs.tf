output "parameter_arns" {
  description = "Map of environment variable name to SSM parameter ARN, for ECS task secrets."
  value = merge(
    { for key, p in aws_ssm_parameter.generated : key => p.arn },
    { for key, p in aws_ssm_parameter.manual : key => p.arn },
  )
}

output "parameter_path" {
  description = "Prefix shared by every parameter of this environment."
  value       = local.prefix
}

output "manual_parameter_names" {
  description = "Parameters that still need their real value from you."
  value       = sort([for p in aws_ssm_parameter.manual : p.name])
}
