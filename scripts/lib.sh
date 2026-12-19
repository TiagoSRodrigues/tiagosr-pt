#!/usr/bin/env bash
# Shared helpers for the scripts in this folder. Source it; do not run it.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PRIMARY_REGION="eu-south-2"
export GLOBAL_REGION="us-east-1"
export DOMAIN="tiagosr.pt"
export CDK_DISABLE_CLI_TELEMETRY=1

log() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

require() {
  for cmd in "$@"; do
    command -v "$cmd" >/dev/null 2>&1 || die "$cmd is not installed"
  done
}

# Prints the account of the current AWS credentials, or fails.
aws_account() {
  aws sts get-caller-identity --query Account --output text 2>/dev/null \
    || die "no AWS credentials: sign in first (for example: aws sso login)"
}

# resource_name <account> <region> <component> <name>: same rule as the CDK code.
resource_name() {
  (cd "$REPO_ROOT" && uv run --frozen --quiet python -c \
    'import sys; from tiagosr_infra.naming import resource_name as n; print(n(*sys.argv[1:5]))' \
    "$@")
}

# Prints -c flags for things that may already exist in the account and must be reused:
# the GitHub OIDC provider and a dimensional SERVICE cost anomaly monitor (one each allowed).
detect_context() {
  local account="$1" provider monitor
  provider="arn:aws:iam::${account}:oidc-provider/token.actions.githubusercontent.com"
  if aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$provider" \
      >/dev/null 2>&1; then
    # Reuse it unless this project's own stack created it.
    local owner
    owner=$(aws iam list-open-id-connect-provider-tags --open-id-connect-provider-arn \
      "$provider" --query "Tags[?Key=='project'].Value | [0]" --output text 2>/dev/null || true)
    if [[ "$owner" != "tiagosr" ]]; then
      printf -- '-c githubOidcProviderArn=%s ' "$provider"
    fi
  fi
  monitor=$(aws ce get-anomaly-monitors --region "$GLOBAL_REGION" \
    --query "AnomalyMonitors[?MonitorType=='DIMENSIONAL' && MonitorDimension=='SERVICE' && !starts_with(MonitorName, '$(resource_name "$account" "$GLOBAL_REGION" ops anomaly)')].MonitorArn | [0]" \
    --output text 2>/dev/null || true)
  if [[ -n "$monitor" && "$monitor" != "None" ]]; then
    printf -- '-c anomalyMonitorArn=%s ' "$monitor"
  fi
  # Google sign-in is set up outside CloudFormation (scripts/google-idp.sh); offer it to the
  # dashboard client once it exists.
  local pool
  pool=$(user_pool_id "$account" 2>/dev/null || true)
  if [[ -n "$pool" ]] && aws cognito-idp describe-identity-provider --region "$PRIMARY_REGION" \
      --user-pool-id "$pool" --provider-name Google >/dev/null 2>&1; then
    printf -- '-c googleIdp=true '
  fi
}

# Prints the id of the portal's Cognito user pool, or fails if it is not deployed yet.
user_pool_id() {
  local name id
  name=$(resource_name "$1" "$PRIMARY_REGION" auth users)
  id=$(aws cognito-idp list-user-pools --region "$PRIMARY_REGION" --max-results 60 \
    --query "UserPools[?Name=='$name'].Id | [0]" --output text)
  [[ -n "$id" && "$id" != "None" ]] || die "user pool $name not found: deploy the Auth stack first"
  printf '%s' "$id"
}

# Prints the status of a CloudFormation stack, or NONE if it does not exist.
stack_status() {
  aws cloudformation describe-stacks --region "$2" --stack-name "$1" \
    --query "Stacks[0].StackStatus" --output text 2>/dev/null || printf 'NONE'
}

# Fails unless the apex domain resolves. Cognito refuses a custom sign-in domain
# (auth.tiagosr.pt) with a bare "Invalid request" until its parent has an A record.
require_apex_dns() {
  local rc=0
  curl -s -o /dev/null --max-time 15 "https://$DOMAIN" || rc=$?
  if [[ $rc -eq 6 ]]; then
    die "$DOMAIN does not resolve yet, and the Auth stack needs it. Deploy Web, add the \
Cloudflare records of docs/runbooks/first-deploy.md step 4, wait until https://$DOMAIN \
opens, then deploy again."
  fi
}

cdk() {
  (cd "$REPO_ROOT/infra" && pnpm exec cdk "$@")
}
