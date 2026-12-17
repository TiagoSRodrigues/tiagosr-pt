#!/usr/bin/env bash
# Month-to-date cost per service, in USD (Cost Explorer; each call costs 0.01 USD).
source "$(dirname "$0")/lib.sh"
require aws

aws_account >/dev/null
start=$(date -u +%Y-%m-01)
end=$(date -u -d tomorrow +%Y-%m-%d 2>/dev/null || date -u -v+1d +%Y-%m-%d)
aws ce get-cost-and-usage --region "$GLOBAL_REGION" \
  --time-period "Start=$start,End=$end" --granularity MONTHLY --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --query "ResultsByTime[0].Groups[].[Keys[0],Metrics.UnblendedCost.Amount]" \
  --output table
