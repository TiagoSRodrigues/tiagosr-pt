#!/usr/bin/env bash
# Deploy from a laptop with your own credentials (CI normally does this).
# Usage: scripts/deploy.sh [Stack ...]   (default: all stacks)
source "$(dirname "$0")/lib.sh"
require aws uv pnpm curl

account=$(aws_account)
read -r -p "Deploy to account $account? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "stopped"

stacks=("$@")
[[ ${#stacks[@]} -eq 0 ]] && stacks=(--all)
# Auth (and Api, which depends on it) need the landing page live and a clean auth stack.
needs_auth=false
for s in "${stacks[@]}"; do
  case "$(printf '%s' "$s" | tr '[:upper:]' '[:lower:]')" in
    --all | *auth* | *api*) needs_auth=true ;;
  esac
done
if $needs_auth; then
  auth_stack=$(resource_name "$account" "$PRIMARY_REGION" stack auth)
  status=$(stack_status "$auth_stack" "$PRIMARY_REGION")
  if [[ "$status" == "ROLLBACK_COMPLETE" || "$status" == "ROLLBACK_FAILED" ]]; then
    die "$auth_stack is in $status after a failed first deploy. Run scripts/clean-failed-auth.sh, then deploy again."
  fi
  [[ "$status" == "NONE" ]] && require_apex_dns
fi

extra=$(detect_context "$account")
# shellcheck disable=SC2086
cdk deploy "${stacks[@]}" --require-approval broadening --progress events $extra
