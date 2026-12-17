#!/usr/bin/env bash
# One-time setup from Tiago's machine, with his own AWS credentials:
#   1. cdk bootstrap in eu-south-2 and us-east-1
#   2. the SSM parameter holding the alert e-mail address
#   3. first deploy of the ops stack (budgets, kill switch, GitHub OIDC roles)
# Safe to run again. See docs/runbooks/first-deploy.md.
source "$(dirname "$0")/lib.sh"
require aws uv pnpm

account=$(aws_account)
log "AWS account: $account"
read -r -p "Is this the tiagosr.pt production account? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "stopped"

log "Installing dependencies"
(cd "$REPO_ROOT" && uv sync --frozen && pnpm install --frozen-lockfile)

log "Bootstrapping CDK in $PRIMARY_REGION and $GLOBAL_REGION"
tags=(--tags project=tiagosr --tags app=tiagosr --tags env=prod --tags managedBy=cdk
  --tags component=backend --tags version=v1.0.0 --tags Monitoring=basic
  --tags AutoShutdown=false --tags Patch=scheduled)
cdk bootstrap "aws://$account/$PRIMARY_REGION" "aws://$account/$GLOBAL_REGION" "${tags[@]}"

param=$(resource_name "$account" "$GLOBAL_REGION" param alert-email)
if current=$(aws ssm get-parameter --region "$GLOBAL_REGION" --name "$param" \
    --query Parameter.Value --output text 2>/dev/null); then
  log "Alert e-mail parameter $param exists ($current)"
else
  read -r -p "E-mail address for cost alerts: " email
  [[ "$email" == *@*.* ]] || die "that does not look like an e-mail address"
  aws ssm put-parameter --region "$GLOBAL_REGION" --name "$param" --type String \
    --value "$email" --description "tiagosr.pt cost and ops alert address" \
    --tags Key=project,Value=tiagosr Key=app,Value=tiagosr Key=env,Value=prod \
      Key=managedBy,Value=script Key=component,Value=backend Key=version,Value=v1.0.0 \
      Key=Monitoring,Value=basic Key=AutoShutdown,Value=false Key=Patch,Value=scheduled \
    >/dev/null
  log "Created $param"
fi

extra=$(detect_context "$account")
[[ -n "$extra" ]] && log "Reusing existing resources: $extra"

ops_stack=$(resource_name "$account" "$GLOBAL_REGION" stack ops)
log "Deploying $ops_stack"
# shellcheck disable=SC2086
cdk deploy Ops --require-approval broadening $extra

log "Done. Next steps (docs/runbooks/first-deploy.md):"
cat <<NEXT
  - Confirm the SNS subscription e-mail AWS just sent you.
  - In GitHub, add the secrets AWS_DEPLOY_ROLE_ARN and AWS_DIFF_ROLE_ARN from the outputs above.
$( [[ -n "$extra" ]] && echo "  - Add the repository variable CDK_EXTRA_CONTEXT = $extra" )
  - Then run scripts/deploy.sh Cert and add the validation CNAMEs it shows in Cloudflare.
NEXT
