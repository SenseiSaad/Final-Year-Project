#!/usr/bin/env bash
# Pause the app between demos to save money, or bring it back.
#
#   AWS_REGION=ap-southeast-1 bash scripts/aws/scale.sh 0    # pause: no tasks run (saves about $35 a month)
#   AWS_REGION=ap-southeast-1 bash scripts/aws/scale.sh 1    # resume
#
# The load balancer keeps running while paused (about $25 a month with its IP addresses). To stop paying
# for it too, use terraform destroy (see infra/README.md). The next terraform apply sets the autoscaling
# minimum back to the configured value.
set -euo pipefail

count="${1:?usage: scale.sh <tasks per service, 0 to pause>}"
region="${AWS_REGION:?set AWS_REGION}"
name="${NAME:-docutrust-prod}"
max="${MAX_TASKS:-2}"
[ "$count" -le "$max" ] || max="$count"

for service in api web; do
  aws application-autoscaling register-scalable-target --region "$region" --service-namespace ecs \
    --resource-id "service/$name/$service" --scalable-dimension ecs:service:DesiredCount \
    --min-capacity "$count" --max-capacity "$max" >/dev/null
  aws ecs update-service --region "$region" --cluster "$name" --service "$service" --desired-count "$count" >/dev/null
  echo "$service: $count task(s)"
done
