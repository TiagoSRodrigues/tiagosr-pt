#!/usr/bin/env bash
# Print a resource name for the current AWS account in eu-south-2 (or REGION).
# Usage: scripts/name.sh <component> <name>     e.g. scripts/name.sh param google-client-id
source "$(dirname "$0")/lib.sh"
require aws uv

[[ $# -eq 2 ]] || die "usage: $0 <component> <name>"
resource_name "$(aws_account)" "${REGION:-$PRIMARY_REGION}" "$1" "$2"
