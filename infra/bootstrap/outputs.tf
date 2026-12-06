output "state_bucket" {
  description = "S3 bucket that holds the main stack's state."
  value       = aws_s3_bucket.state.bucket
}

output "deploy_role_arn" {
  description = "Role for the Deploy workflow (GitHub variable AWS_DEPLOY_ROLE_ARN)."
  value       = aws_iam_role.deploy.arn
}

output "terraform_plan_role_arn" {
  description = "Role for terraform plan on pull requests (GitHub variable AWS_TF_PLAN_ROLE_ARN)."
  value       = aws_iam_role.plan.arn
}

output "terraform_apply_role_arn" {
  description = "Role for terraform apply (GitHub variable AWS_TF_APPLY_ROLE_ARN)."
  value       = aws_iam_role.apply.arn
}

output "backend_config" {
  description = "Save as infra/aws/backend.hcl, then: terraform -chdir=infra/aws init -backend-config=backend.hcl"
  value       = <<-EOT
    bucket = "${aws_s3_bucket.state.bucket}"
    region = "${var.aws_region}"
  EOT
}

output "github_variables" {
  description = "Run these once (GitHub CLI) so the workflows know where to deploy."
  value       = <<-EOT
    gh variable set AWS_REGION --body "${var.aws_region}"
    gh variable set TF_STATE_BUCKET --body "${aws_s3_bucket.state.bucket}"
    gh variable set AWS_DEPLOY_ROLE_ARN --body "${aws_iam_role.deploy.arn}"
    gh variable set AWS_TF_PLAN_ROLE_ARN --body "${aws_iam_role.plan.arn}"
    gh variable set AWS_TF_APPLY_ROLE_ARN --body "${aws_iam_role.apply.arn}"
  EOT
}
