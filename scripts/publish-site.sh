#!/usr/bin/env bash
# Upload a built site to the site bucket and refresh CloudFront.
# Usage: scripts/publish-site.sh landing|app   (build it first: pnpm build)
# CI runs this after `cdk deploy`; the deploy role may write only to the site prefixes.
source "$(dirname "$0")/lib.sh"
require aws uv

site="${1:-landing}"
case "$site" in
  landing) dist="$REPO_ROOT/frontend/landing/dist" assets="_astro" distribution_output=LandingDistributionId ;;
  app) dist="$REPO_ROOT/frontend/dashboard/dist" assets="assets" distribution_output=AppDistributionId ;;
  *) die "unknown site $site: use landing or app" ;;
esac
[[ -f "$dist/index.html" ]] || die "no build in $dist: run pnpm build first"

account=$(aws_account)
stack=$(resource_name "$account" "$PRIMARY_REGION" stack web)
output() { # output <stack> <key>
  aws cloudformation describe-stacks --region "$PRIMARY_REGION" --stack-name "$1" \
    --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue" --output text
}
bucket=$(output "$stack" SiteBucketName)
distribution=$(output "$stack" "$distribution_output")
[[ -n "$bucket" && "$bucket" != "None" ]] || die "stack $stack has no SiteBucketName output"

if [[ "$site" == "app" ]]; then
  # The dashboard reads its settings at start-up: one build serves local and AWS.
  auth_stack=$(resource_name "$account" "$PRIMARY_REGION" stack auth)
  issuer=$(output "$auth_stack" Issuer)
  client_id=$(output "$auth_stack" DashboardClientId)
  [[ -n "$client_id" && "$client_id" != "None" ]] || die "deploy the Auth stack first"
  ISSUER="$issuer" CLIENT_ID="$client_id" python3 -c '
import json, os
print(json.dumps({
    "apiUrl": "https://api.tiagosr.pt",
    "auth": {
        "mode": "cognito",
        "authority": os.environ["ISSUER"],
        "clientId": os.environ["CLIENT_ID"],
        "signInDomain": "auth.tiagosr.pt",
    },
}, indent=2))' >"$dist/config.json"
fi

log "Uploading $site to s3://$bucket/$site"
# Fingerprinted assets first, cached for a year; pages after, always revalidated. Old
# assets are removed last, so a visitor mid-deploy never gets a page without its CSS.
aws s3 sync "$dist/$assets" "s3://$bucket/$site/$assets" --only-show-errors \
  --cache-control "public, max-age=31536000, immutable"
aws s3 sync "$dist" "s3://$bucket/$site" --only-show-errors --delete --exclude "$assets/*" \
  --cache-control "public, max-age=0, must-revalidate"
aws s3 sync "$dist/$assets" "s3://$bucket/$site/$assets" --only-show-errors --delete \
  --cache-control "public, max-age=31536000, immutable"

log "Invalidating CloudFront $distribution"
aws cloudfront create-invalidation --distribution-id "$distribution" --paths "/*" \
  --query Invalidation.Id --output text
