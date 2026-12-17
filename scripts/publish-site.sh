#!/usr/bin/env bash
# Upload a built site to the site bucket and refresh CloudFront.
# Usage: scripts/publish-site.sh [landing]   (build it first: pnpm build)
# CI runs this after `cdk deploy`; the deploy role may write only to the site prefixes.
source "$(dirname "$0")/lib.sh"
require aws uv

site="${1:-landing}"
[[ "$site" == "landing" ]] || die "unknown site $site (only landing exists until Phase 2)"
dist="$REPO_ROOT/frontend/$site/dist"
[[ -f "$dist/index.html" ]] || die "no build in $dist: run pnpm build first"

account=$(aws_account)
stack=$(resource_name "$account" "$PRIMARY_REGION" stack web)
output() {
  aws cloudformation describe-stacks --region "$PRIMARY_REGION" --stack-name "$stack" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
bucket=$(output SiteBucketName)
distribution=$(output LandingDistributionId)
[[ -n "$bucket" && "$bucket" != "None" ]] || die "stack $stack has no SiteBucketName output"

log "Uploading $site to s3://$bucket/$site"
# Fingerprinted assets first, cached for a year; pages after, always revalidated. Old
# assets are removed last, so a visitor mid-deploy never gets a page without its CSS.
aws s3 sync "$dist/_astro" "s3://$bucket/$site/_astro" --only-show-errors \
  --cache-control "public, max-age=31536000, immutable"
aws s3 sync "$dist" "s3://$bucket/$site" --only-show-errors --delete --exclude "_astro/*" \
  --cache-control "public, max-age=0, must-revalidate"
aws s3 sync "$dist/_astro" "s3://$bucket/$site/_astro" --only-show-errors --delete \
  --cache-control "public, max-age=31536000, immutable"

log "Invalidating CloudFront $distribution"
aws cloudfront create-invalidation --distribution-id "$distribution" --paths "/*" \
  --query Invalidation.Id --output text
