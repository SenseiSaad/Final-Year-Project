#!/usr/bin/env bash
# Rolls a new image tag out to ECS. The Deploy workflow runs this after pushing both images; you can run it
# by hand too (with AWS credentials that may deploy).
#
#   AWS_REGION=ap-southeast-1 bash scripts/aws/deploy.sh <image-tag>
#
# 1. Copies the newest task definitions (their settings come from Terraform) with the new image tag.
# 2. Runs the database migrations once, as a one-off task, and stops if they fail.
# 3. Rolls the API, then the website, and waits until each new version is healthy. A version that never
#    becomes healthy is rolled back by ECS (deployment circuit breaker) and this script fails.
set -euo pipefail

tag="${1:?usage: deploy.sh <image-tag>}"
region="${AWS_REGION:?set AWS_REGION}"
name="${NAME:-docutrust-prod}"
cluster="$name"
registry="${REGISTRY:-$(aws sts get-caller-identity --query Account --output text).dkr.ecr.$region.amazonaws.com}"
export AWS_DEFAULT_REGION="$region"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

say() { printf '\n==> %s\n' "$*"; }

# family, image -> ARN of a new revision that runs that image
new_revision() {
  local family="$1" image="$2"
  aws ecs describe-task-definition --task-definition "$family" --query taskDefinition --output json \
    | jq --arg image "$image" '
        .containerDefinitions[0].image = $image
        | del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .compatibilities,
              .registeredAt, .registeredBy, .deregisteredAt)' \
    > "$work/$family.json"
  aws ecs register-task-definition --cli-input-json "file://$work/$family.json" \
    --query taskDefinition.taskDefinitionArn --output text
}

# service, task definition ARN: update it and wait for the new version to finish rolling out
roll() {
  local service="$1" revision="$2" desired state primary
  desired="$(aws ecs describe-services --cluster "$cluster" --services "$service" --query 'services[0].desiredCount' --output text)"
  [ "$desired" -ge 1 ] 2>/dev/null || desired=1
  aws ecs update-service --cluster "$cluster" --service "$service" --task-definition "$revision" \
    --desired-count "$desired" >/dev/null
  for _ in $(seq 1 90); do # up to 15 minutes
    read -r state primary < <(aws ecs describe-services --cluster "$cluster" --services "$service" \
      --query 'services[0].deployments[?status==`PRIMARY`] | [0].[rolloutState, taskDefinition]' --output text)
    if [ "$primary" != "$revision" ]; then
      echo "ECS rolled $service back to the previous version: the new one did not become healthy." >&2
      return 1
    fi
    case "$state" in
      COMPLETED) echo "$service is running ${revision##*/}"; return 0 ;;
      FAILED) echo "The $service rollout failed. See: aws ecs describe-services --cluster $cluster --services $service" >&2; return 1 ;;
    esac
    sleep 10
  done
  echo "Timed out waiting for $service." >&2
  return 1
}

say "New task definitions for $tag"
api_revision="$(new_revision "$name-api" "$registry/$name-api:$tag")"
web_revision="$(new_revision "$name-web" "$registry/$name-web:$tag")"
echo "api: ${api_revision##*/}"
echo "web: ${web_revision##*/}"

say "Database migrations (one-off task)"
network="$(aws ecs describe-services --cluster "$cluster" --services api --query 'services[0].networkConfiguration' --output json)"
overrides='{"containerOverrides":[{"name":"api","command":["python","-c","print(\"migrations finished\")"],"environment":[{"name":"DOCUTRUST_RUN_MIGRATIONS","value":"1"}]}]}'
task="$(aws ecs run-task --cluster "$cluster" --task-definition "$api_revision" --launch-type FARGATE \
  --network-configuration "$network" --overrides "$overrides" --started-by deploy-migrations \
  --query 'tasks[0].taskArn' --output text)"
aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task"
code="$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].containers[0].exitCode' --output text)"
if [ "$code" != "0" ]; then
  echo "Migrations failed (exit code $code). Last log lines:" >&2
  aws logs get-log-events --log-group-name "/ecs/$name/api" --log-stream-name "api/api/${task##*/}" \
    --limit 40 --query 'events[].message' --output text >&2 || true
  exit 1
fi
echo "Migrations applied."

say "Rolling out the API"
roll api "$api_revision"

say "Rolling out the website"
roll web "$web_revision"

say "Deployed $tag"
