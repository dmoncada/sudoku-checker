#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  printf 'Usage: %s PROJECT_ID STATE_BUCKET [REGION]\n' "$0" >&2
  exit 2
fi

project_id=$1
state_bucket=$2
region=${3:-us-central1}

if [[ ! $project_id =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ||
      ! $state_bucket =~ ^[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]$ ||
      ! $region =~ ^[a-z]+-[a-z]+[0-9]+$ ]]; then
  printf 'Use a GCP project ID, a bucket name without gs://, and a GCP region.\n' >&2
  exit 2
fi

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
infra_dir="$project_dir/infra"
config="$infra_dir/deploy.auto.tfvars"

project_setting=$(printf 'project_id = "%s"' "$project_id")
region_setting=$(printf 'region = "%s"' "$region")
if [[ -e $config ]]; then
  if ! grep -Fxq -- "$project_setting" "$config" || ! grep -Fxq -- "$region_setting" "$config"; then
    printf 'The project or region in %s differs. Use a separate checkout for another deployment.\n' "$config" >&2
    exit 2
  fi
else
  printf '%s\n%s\n' "$project_setting" "$region_setting" > "$config"
fi

tofu -chdir="$infra_dir" init -reconfigure \
  -backend-config="bucket=$state_bucket" -backend-config="prefix=sudoku"
tofu -chdir="$infra_dir" apply -target=google_artifact_registry_repository.app
