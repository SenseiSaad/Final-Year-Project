# Two Fargate services in one cluster:
#   web  Next.js, behind the load balancer. Forwards /api/workspace/ to the API with the origin secret.
#   api  Django + gunicorn. Reached by the website at api.<name>.internal (Cloud Map private DNS), and by
#        the load balancer only for /admin. Not reachable from the internet otherwise.
#
# Terraform owns the infrastructure and the task definition's settings. The Deploy workflow owns which
# image runs: it copies the latest task definition, swaps in the new image tag and rolls the service.
# That is why the services ignore task_definition and desired_count after creation.

data "aws_caller_identity" "current" {}

locals {
  account_id    = data.aws_caller_identity.current.account_id
  namespace     = "${var.name}.internal"
  api_host      = "api.${local.namespace}"
  api_url       = "http://${local.api_host}:8000"
  architecture  = upper(var.cpu_architecture)
  upload_bytes  = var.max_upload_mb * 1024 * 1024
  secret_arns   = values(var.secrets)
  web_secrets   = { for k, v in var.secrets : k => v if contains(["DOCUTRUST_ORIGIN_SECRET"], k) }
  ollama_env    = var.ollama_base_url == "" ? {} : { DOCUTRUST_OLLAMA_BASE_URL = var.ollama_base_url }
  bedrock_model = length(var.bedrock_model_arns) > 0 ? var.bedrock_model_arns : ["arn:aws:bedrock:*::foundation-model/*", "arn:aws:bedrock:*:${local.account_id}:inference-profile/*"]

  api_environment = merge(
    {
      DJANGO_DEBUG                   = "0"
      DJANGO_ALLOWED_HOSTS           = join(",", [local.api_host, var.site_host])
      DOCUTRUST_BEHIND_PROXY         = "1"
      DOCUTRUST_TRUSTED_PROXY_HOPS   = "1"
      DOCUTRUST_COOKIE_SECURE        = var.cookie_secure ? "1" : "0"
      DOCUTRUST_CSRF_TRUSTED_ORIGINS = var.site_url
      DOCUTRUST_SITE_URL             = var.site_url
      DOCUTRUST_STORAGE              = "s3"
      DOCUTRUST_S3_BUCKET            = var.uploads_bucket_name
      DOCUTRUST_S3_REGION            = var.region
      DOCUTRUST_AI_MODE              = var.ai_mode
      DOCUTRUST_MAX_UPLOAD_BYTES     = tostring(local.upload_bytes)
      DOCUTRUST_RUN_MIGRATIONS       = "0" # the Deploy workflow runs migrations once, as a separate task
      DOCUTRUST_LOG_LEVEL            = "INFO"
      WEB_CONCURRENCY                = "2"
      GUNICORN_THREADS               = "8"
    },
    local.ollama_env,
    var.api_environment,
  )

  web_environment = {
    DJANGO_API_URL        = local.api_url
    DOCUTRUST_MAX_FILE_MB = tostring(var.max_upload_mb)
    NEXT_PUBLIC_SITE_URL  = var.site_url
  }
}

# ---- Cluster ------------------------------------------------------------------------------------

resource "aws_ecs_cluster" "this" {
  name = var.name

  setting {
    name  = "containerInsights"
    value = var.container_insights ? "enabled" : "disabled"
  }
}

resource "aws_cloudwatch_log_group" "service" {
  for_each          = toset(["api", "web"])
  name              = "/ecs/${var.name}/${each.key}"
  retention_in_days = var.log_retention_days
}

# ---- Private DNS: the website finds the API at api.<name>.internal --------------------------------

resource "aws_service_discovery_private_dns_namespace" "this" {
  name        = local.namespace
  description = "Private names for ${var.name} services"
  vpc         = var.vpc_id
}

resource "aws_service_discovery_service" "api" {
  name = "api"

  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.this.id
    routing_policy = "MULTIVALUE"

    dns_records {
      type = "A"
      ttl  = 10
    }
  }
  # No health check block: ECS registers each task's IP when it is healthy and removes it when it stops
}

# ---- Security groups ----------------------------------------------------------------------------

resource "aws_security_group" "web" {
  name        = "${var.name}-web"
  description = "Website tasks: only the load balancer may connect"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-web" }
}

resource "aws_vpc_security_group_ingress_rule" "web_from_alb" {
  security_group_id            = aws_security_group.web.id
  description                  = "Load balancer to Next.js"
  referenced_security_group_id = var.alb_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 3000
  to_port                      = 3000
}

resource "aws_vpc_security_group_egress_rule" "web_out" {
  security_group_id = aws_security_group.web.id
  description       = "API over the VPC, image pulls and AWS APIs over the internet"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_security_group" "api" {
  name        = "${var.name}-api"
  description = "API tasks: only the website and the load balancer (admin) may connect"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-api" }
}

resource "aws_vpc_security_group_ingress_rule" "api_from_web" {
  security_group_id            = aws_security_group.api.id
  description                  = "Website to Django"
  referenced_security_group_id = aws_security_group.web.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_ingress_rule" "api_from_alb" {
  security_group_id            = aws_security_group.api.id
  description                  = "Load balancer to Django (admin and health checks)"
  referenced_security_group_id = var.alb_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_egress_rule" "api_out" {
  security_group_id = aws_security_group.api.id
  description       = "Neon Postgres, model APIs, S3 and image pulls"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

# ---- IAM: one role to start tasks, one role per service for what the code itself may do ------------

data "aws_iam_policy_document" "ecs_tasks_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${var.name}-ecs-execution"
  description        = "ECS agent: pull images, write logs, read this environment's secrets"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

resource "aws_iam_role_policy_attachment" "execution_managed" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "execution_secrets" {
  statement {
    sid       = "ReadThisEnvironmentsSecrets"
    actions   = ["ssm:GetParameters"]
    resources = local.secret_arns
  }
}

resource "aws_iam_role_policy" "execution_secrets" {
  name   = "read-secrets"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.execution_secrets.json
}

# ECS Exec (aws ecs execute-command) opens a shell in a running task through SSM
data "aws_iam_policy_document" "exec" {
  statement {
    sid = "EcsExec"
    actions = [
      "ssmmessages:CreateControlChannel",
      "ssmmessages:CreateDataChannel",
      "ssmmessages:OpenControlChannel",
      "ssmmessages:OpenDataChannel",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role" "api_task" {
  name               = "${var.name}-api-task"
  description        = "What the Django code may do: its upload bucket, optional Bedrock, ECS Exec"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

data "aws_iam_policy_document" "api_task" {
  source_policy_documents = [data.aws_iam_policy_document.exec.json]

  statement {
    sid       = "ListUploads"
    actions   = ["s3:ListBucket"]
    resources = [var.uploads_bucket_arn]
  }

  statement {
    sid       = "ReadWriteUploads"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:GetObjectVersion"]
    resources = ["${var.uploads_bucket_arn}/*"]
  }

  dynamic "statement" {
    for_each = var.enable_bedrock ? [1] : []
    content {
      sid       = "InvokeBedrockModels"
      actions   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
      resources = local.bedrock_model
    }
  }
}

resource "aws_iam_role_policy" "api_task" {
  name   = "api"
  role   = aws_iam_role.api_task.id
  policy = data.aws_iam_policy_document.api_task.json
}

resource "aws_iam_role" "web_task" {
  name               = "${var.name}-web-task"
  description        = "What the Next.js server may do: only ECS Exec"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

resource "aws_iam_role_policy" "web_task" {
  name   = "web"
  role   = aws_iam_role.web_task.id
  policy = data.aws_iam_policy_document.exec.json
}

# ---- Task definitions ---------------------------------------------------------------------------

resource "aws_ecs_task_definition" "api" {
  family                   = "${var.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.api_cpu
  memory                   = var.api_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.api_task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = local.architecture
  }

  container_definitions = jsonencode([
    {
      name      = "api"
      image     = "${var.image_repositories["api"]}:${var.image_tag}"
      essential = true
      portMappings = [
        { name = "http", containerPort = 8000, protocol = "tcp", appProtocol = "http" }
      ]
      environment = [for k in sort(keys(local.api_environment)) : { name = k, value = local.api_environment[k] }]
      secrets     = [for k in sort(keys(var.secrets)) : { name = k, valueFrom = var.secrets[k] }]
      healthCheck = {
        command     = ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/api/workspace/health/ || exit 1"]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 60
      }
      linuxParameters = { initProcessEnabled = true }
      stopTimeout     = 30
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.service["api"].name
          awslogs-region        = var.region
          awslogs-stream-prefix = "api"
          mode                  = "non-blocking"
          max-buffer-size       = "25m"
        }
      }
    }
  ])
}

resource "aws_ecs_task_definition" "web" {
  family                   = "${var.name}-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.web_cpu
  memory                   = var.web_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.web_task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = local.architecture
  }

  container_definitions = jsonencode([
    {
      name      = "web"
      image     = "${var.image_repositories["web"]}:${var.image_tag}"
      essential = true
      portMappings = [
        { name = "http", containerPort = 3000, protocol = "tcp", appProtocol = "http" }
      ]
      environment = [for k in sort(keys(local.web_environment)) : { name = k, value = local.web_environment[k] }]
      secrets     = [for k in sort(keys(local.web_secrets)) : { name = k, valueFrom = local.web_secrets[k] }]
      healthCheck = {
        command     = ["CMD-SHELL", "wget -qO- http://127.0.0.1:3000/ >/dev/null || exit 1"]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 30
      }
      linuxParameters = { initProcessEnabled = true }
      stopTimeout     = 30
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.service["web"].name
          awslogs-region        = var.region
          awslogs-stream-prefix = "web"
          mode                  = "non-blocking"
          max-buffer-size       = "25m"
        }
      }
    }
  ])
}

# ---- Services -----------------------------------------------------------------------------------

# Target groups must be attached to a listener before a service can register with them
resource "terraform_data" "load_balancer_ready" {
  input = var.load_balancer_ready
}

resource "aws_ecs_service" "api" {
  name                              = "api"
  cluster                           = aws_ecs_cluster.this.id
  task_definition                   = aws_ecs_task_definition.api.arn
  desired_count                     = var.min_tasks
  launch_type                       = "FARGATE"
  platform_version                  = "LATEST"
  enable_execute_command            = true
  health_check_grace_period_seconds = 90
  propagate_tags                    = "SERVICE"
  wait_for_steady_state             = false

  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = var.api_target_group_arn
    container_name   = "api"
    container_port   = 8000
  }

  service_registries {
    registry_arn = aws_service_discovery_service.api.arn
  }

  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }

  depends_on = [terraform_data.load_balancer_ready, aws_iam_role_policy.execution_secrets]
}

resource "aws_ecs_service" "web" {
  name                              = "web"
  cluster                           = aws_ecs_cluster.this.id
  task_definition                   = aws_ecs_task_definition.web.arn
  desired_count                     = var.min_tasks
  launch_type                       = "FARGATE"
  platform_version                  = "LATEST"
  enable_execute_command            = true
  health_check_grace_period_seconds = 60
  propagate_tags                    = "SERVICE"
  wait_for_steady_state             = false

  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [aws_security_group.web.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = var.web_target_group_arn
    container_name   = "web"
    container_port   = 3000
  }

  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }

  depends_on = [terraform_data.load_balancer_ready, aws_iam_role_policy.execution_secrets]
}

# ---- Autoscaling: add a task when average CPU stays above the target ------------------------------

locals {
  services = {
    api = aws_ecs_service.api.name
    web = aws_ecs_service.web.name
  }
}

resource "aws_appautoscaling_target" "service" {
  for_each = local.services

  service_namespace  = "ecs"
  resource_id        = "service/${aws_ecs_cluster.this.name}/${each.value}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = var.min_tasks
  max_capacity       = var.max_tasks
}

resource "aws_appautoscaling_policy" "cpu" {
  for_each = aws_appautoscaling_target.service

  name               = "${var.name}-${each.key}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = each.value.service_namespace
  resource_id        = each.value.resource_id
  scalable_dimension = each.value.scalable_dimension

  target_tracking_scaling_policy_configuration {
    target_value       = var.cpu_target_percent
    scale_in_cooldown  = 300
    scale_out_cooldown = 60

    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}
