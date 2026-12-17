#!/usr/bin/env bash
# Deploy from a laptop with your own credentials (CI normally does this).
# Usage: scripts/deploy.sh [Stack ...]   (default: all stacks)
source "$(dirname "$0")/lib.sh"
require aws uv pnpm

account=$(aws_account)
read -r -p "Deploy to account $account? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "stopped"
extra=$(detect_context "$account")
stacks=("$@")
[[ ${#stacks[@]} -eq 0 ]] && stacks=(--all)
# shellcheck disable=SC2086
cdk deploy "${stacks[@]}" --require-approval broadening --progress events $extra
