#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 0 ]]; then
  printf 'Usage: %s\n' "$0" >&2
  exit 2
fi

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
infra_dir="$project_dir/infra"

image_repository=$(tofu -chdir="$infra_dir" output -raw image_repository)
tag=$(date -u +%Y%m%d-%H%M%S)
build_metadata=$(mktemp "${TMPDIR:-/tmp}/sudoku-build.XXXXXX")
trap 'rm -f -- "$build_metadata"' EXIT

gcloud auth configure-docker "${image_repository%%/*}"
docker buildx build --platform linux/amd64 --push \
  --tag "$image_repository:$tag" --metadata-file "$build_metadata" "$project_dir"

image_digest=$(jq -er '."containerimage.digest" | select(test("^sha256:[0-9a-f]{64}$"))' "$build_metadata")
printf 'image_digest = "%s"\n' "$image_digest" > "$infra_dir/release.auto.tfvars"

tofu -chdir="$infra_dir" apply
service_url=$(tofu -chdir="$infra_dir" output -raw service_url)
printf '%s\n' "$service_url"
