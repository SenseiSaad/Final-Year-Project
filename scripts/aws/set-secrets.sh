#!/usr/bin/env bash
# Stores the secrets only you can provide in SSM Parameter Store. Run it once after terraform apply,
# and again whenever one changes (then redeploy so new tasks pick it up).
#
#   AWS_REGION=ap-southeast-1 bash scripts/aws/set-secrets.sh
#
# Each value is typed at a hidden prompt; it never appears on screen, in shell history or on a command line.
# Press Enter on a prompt to keep the current value.
set -euo pipefail

region="${AWS_REGION:-ap-southeast-1}"
prefix="/${PROJECT:-docutrust}/${ENVIRONMENT:-prod}"

describe() {
  case "$1" in
    DATABASE_URL)            echo "Neon pooled connection string (host contains -pooler)" ;;
    DATABASE_URL_UNPOOLED)   echo "Neon direct connection string (no -pooler), used for migrations" ;;
    DOCUTRUST_GEMINI_API_KEY) echo "Gemini API key from aistudio.google.com" ;;
    DOCUTRUST_EMAIL_PASSWORD) echo "SMTP password (for Gmail: an app password)" ;;
    DOCUTRUST_GCAL_CLIENT_SECRET) echo "Google OAuth client secret (Calendar)" ;;
    DOCUTRUST_GCAL_REFRESH_TOKEN) echo "Google OAuth refresh token (Calendar)" ;;
    *) echo "$1" ;;
  esac
}

# Every manual parameter Terraform created for this environment
mapfile -t names < <(aws ssm get-parameters-by-path --region "$region" --path "$prefix" \
  --query 'Parameters[?Description==`Set by hand: scripts/aws/set-secrets.sh`].Name' --output text | tr '\t' '\n' | sed '/^$/d' | sort)
if [ "${#names[@]}" -eq 0 ]; then
  echo "No parameters under $prefix in $region. Run terraform apply in infra/aws first." >&2
  exit 1
fi

tmp="$(mktemp)"
chmod 600 "$tmp"
trap 'rm -f "$tmp"' EXIT

for name in "${names[@]}"; do
  key="${name##*/}"
  read -rsp "$key - $(describe "$key"): " value
  echo
  [ -n "$value" ] || { echo "  kept"; continue; }
  printf '%s' "$value" > "$tmp"
  aws ssm put-parameter --region "$region" --name "$name" --type SecureString --overwrite \
    --value "file://$tmp" >/dev/null
  echo "  saved"
done
unset value
echo
echo "Done. Redeploy (Actions -> Deploy -> Run workflow) so running tasks read the new values."
