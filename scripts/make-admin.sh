#!/usr/bin/env bash
# Make one person the portal admin, after they have signed up once.
# Usage: scripts/make-admin.sh <email>
# Moves them to the "admin" group and records the role on their profile. The admin page
# cannot do this on purpose: no one can promote anyone to admin from the web.
source "$(dirname "$0")/lib.sh"
require aws uv

email="${1:-}"
[[ "$email" == *@* ]] || die "usage: $0 <email>"
account=$(aws_account)
pool=$(user_pool_id "$account")
table=$(resource_name "$account" "$PRIMARY_REGION" db users)

user=$(aws cognito-idp list-users --region "$PRIMARY_REGION" --user-pool-id "$pool" \
  --filter "email = \"$email\"" --query "Users[?UserStatus!='EXTERNAL_PROVIDER'] | [0]" \
  --output json)
[[ "$user" != "null" ]] || die "nobody with e-mail $email has signed up yet"
username=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["Username"])' "$user")
sub=$(python3 -c 'import json,sys; u=json.loads(sys.argv[1]); print(next(a["Value"] for a in u["Attributes"] if a["Name"]=="sub"))' "$user")

read -r -p "Make $email ($sub) an admin in account $account? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "stopped"

for group in user guest; do
  aws cognito-idp admin-remove-user-from-group --region "$PRIMARY_REGION" --user-pool-id "$pool" \
    --username "$username" --group-name "$group" >/dev/null 2>&1 || true
done
aws cognito-idp admin-add-user-to-group --region "$PRIMARY_REGION" --user-pool-id "$pool" \
  --username "$username" --group-name admin
aws dynamodb update-item --region "$PRIMARY_REGION" --table-name "$table" \
  --key "{\"userId\":{\"S\":\"$sub\"}}" --update-expression "SET #r = :admin" \
  --condition-expression "attribute_exists(userId)" \
  --expression-attribute-names '{"#r":"role"}' \
  --expression-attribute-values '{":admin":{"S":"admin"}}'
log "$email is now admin. Sign out and in again for the new role to reach the token."
