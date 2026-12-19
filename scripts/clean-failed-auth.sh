#!/usr/bin/env bash
# Clean up after a failed first deploy of the Auth stack, so it can be deployed again.
#
# A failed first deploy leaves the stack in ROLLBACK_COMPLETE, which CloudFormation can
# only delete (termination protection is on in prod, so it is turned off first). The user
# pool has RemovalPolicy.RETAIN, so the rollback keeps it: an empty, orphaned pool with the
# portal's name, which would confuse scripts/make-admin.sh and the others. This deletes
# such pools too, but only while no Auth stack exists and only pools without users.
#
# Usage: scripts/clean-failed-auth.sh
source "$(dirname "$0")/lib.sh"
require aws uv

account=$(aws_account)
region="$PRIMARY_REGION"
stack=$(resource_name "$account" "$region" stack auth)
pool_name=$(resource_name "$account" "$region" auth users)

status=$(stack_status "$stack" "$region")
case "$status" in
  NONE) log "stack $stack does not exist" ;;
  ROLLBACK_COMPLETE | ROLLBACK_FAILED | DELETE_FAILED)
    read -r -p "Delete stack $stack ($status) in account $account? [y/N] " answer
    [[ "$answer" =~ ^[Yy]$ ]] || die "stopped"
    aws cloudformation update-termination-protection --region "$region" \
      --stack-name "$stack" --no-enable-termination-protection >/dev/null
    aws cloudformation delete-stack --region "$region" --stack-name "$stack"
    log "waiting for the stack to be deleted"
    aws cloudformation wait stack-delete-complete --region "$region" --stack-name "$stack"
    ;;
  *) die "stack $stack is $status: it is not a failed first deploy, so nothing is cleaned up" ;;
esac

pools=$(aws cognito-idp list-user-pools --region "$region" --max-results 60 \
  --query "UserPools[?Name=='$pool_name'].Id" --output text)
for pool in $pools; do
  users=$(aws cognito-idp describe-user-pool --region "$region" --user-pool-id "$pool" \
    --query "UserPool.EstimatedNumberOfUsers" --output text)
  if [[ "$users" != "0" ]]; then
    log "keeping user pool $pool: it has $users user(s)"
    continue
  fi
  read -r -p "Delete the orphaned, empty user pool $pool ($pool_name)? [y/N] " answer
  [[ "$answer" =~ ^[Yy]$ ]] || continue
  for domain in $(aws cognito-idp describe-user-pool --region "$region" --user-pool-id "$pool" \
      --query "[UserPool.CustomDomain, UserPool.Domain]" --output text); do
    [[ "$domain" == "None" ]] && continue
    aws cognito-idp delete-user-pool-domain --region "$region" --user-pool-id "$pool" \
      --domain "$domain"
  done
  # update-user-pool resets everything it is not given, which does not matter for a pool
  # deleted on the next line, except that it refuses to drop e-mail auto-verification while
  # e-mail changes still require verification, so that one is passed again.
  aws cognito-idp update-user-pool --region "$region" --user-pool-id "$pool" \
    --deletion-protection INACTIVE --auto-verified-attributes email
  aws cognito-idp delete-user-pool --region "$region" --user-pool-id "$pool"
  log "deleted user pool $pool"
done
log "done: deploy again with scripts/deploy.sh Auth"
