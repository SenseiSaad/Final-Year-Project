output "dns_name" {
  description = "The load balancer's own address."
  value       = aws_lb.this.dns_name
}

output "arn_suffix" {
  description = "For CloudWatch metrics."
  value       = aws_lb.this.arn_suffix
}

output "security_group_id" {
  value = aws_security_group.alb.id
}

output "web_target_group_arn" {
  value = aws_lb_target_group.web.arn
}

output "api_target_group_arn" {
  value = aws_lb_target_group.api.arn
}

output "target_group_arn_suffixes" {
  description = "For CloudWatch metrics."
  value = {
    web = aws_lb_target_group.web.arn_suffix
    api = aws_lb_target_group.api.arn_suffix
  }
}

output "site_url" {
  description = "Where people open the site."
  value       = local.https ? "https://${var.domain_name}" : "http://${aws_lb.this.dns_name}"
}

output "https" {
  value = local.https
}

output "listener_ready" {
  description = "Depends on every listener and rule, so services can wait until their target groups are attached."
  value       = [aws_lb_listener.http.arn, aws_lb_listener_rule.admin.arn]
}
