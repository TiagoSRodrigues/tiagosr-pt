#!/usr/bin/env bash
# Add or update "Sign in with Google" on the user pool.
#
# Kept out of CloudFormation because the Google client secret would show in the template.
# Before running, create an OAuth client in Google Cloud (docs/runbooks/first-deploy.md) and
# store it in SSM Parameter Store, eu-south-2, as:
#   <hashes>_tiagosr_param_google-client-id      (String)
#   <hashes>_tiagosr_param_google-client-secret  (SecureString)
# Then run this script and deploy again: deploys see the provider and enable it on the client.
source "$(dirname "$0")/lib.sh"
require aws uv

account=$(aws_account)
pool=$(user_pool_id "$account")
id_param=$(resource_name "$account" "$PRIMARY_REGION" param google-client-id)
secret_param=$(resource_name "$account" "$PRIMARY_REGION" param google-client-secret)
client_id=$(aws ssm get-parameter --region "$PRIMARY_REGION" --name "$id_param" \
  --query Parameter.Value --output text) || die "missing SSM parameter $id_param"
client_secret=$(aws ssm get-parameter --region "$PRIMARY_REGION" --name "$secret_param" \
  --with-decryption --query Parameter.Value --output text) || die "missing SSM parameter $secret_param"

details=$(CLIENT_ID="$client_id" CLIENT_SECRET="$client_secret" python3 -c '
import json, os
print(json.dumps({
    "client_id": os.environ["CLIENT_ID"],
    "client_secret": os.environ["CLIENT_SECRET"],
    "authorize_scopes": "openid email profile",
}))')
mapping='{"email":"email","email_verified":"email_verified","name":"name","username":"sub"}'
details_file=$(mktemp)
trap 'rm -f "$details_file"' EXIT
chmod 600 "$details_file"
printf '%s' "$details" >"$details_file"

if aws cognito-idp describe-identity-provider --region "$PRIMARY_REGION" --user-pool-id "$pool" \
    --provider-name Google >/dev/null 2>&1; then
  log "Updating Google sign-in on $pool"
  aws cognito-idp update-identity-provider --region "$PRIMARY_REGION" --user-pool-id "$pool" \
    --provider-name Google --provider-details "file://$details_file" \
    --attribute-mapping "$mapping" >/dev/null
else
  log "Adding Google sign-in to $pool"
  aws cognito-idp create-identity-provider --region "$PRIMARY_REGION" --user-pool-id "$pool" \
    --provider-name Google --provider-type Google --provider-details "file://$details_file" \
    --attribute-mapping "$mapping" >/dev/null
fi
log "Done. Deploy the Auth stack again to show Google on the sign-in page: make deploy"
