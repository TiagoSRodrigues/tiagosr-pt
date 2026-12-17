#!/usr/bin/env bash
# Turn the API off or on by hand, or show its throttling.
# Usage: scripts/api-switch.sh status|disable|enable
# Runs the same kill switch function the 10 EUR budget triggers.
source "$(dirname "$0")/lib.sh"
require aws uv

action="${1:-}"
[[ "$action" =~ ^(status|disable|enable)$ ]] || die "usage: $0 status|disable|enable"
account=$(aws_account)
fn=$(resource_name "$account" "$GLOBAL_REGION" fn killswitch)
out=$(mktemp)
aws lambda invoke --region "$GLOBAL_REGION" --function-name "$fn" \
  --cli-binary-format raw-in-base64-out --payload "{\"action\":\"$action\"}" "$out" >/dev/null
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["message"])' "$out"
rm -f "$out"
