# Deploy from GitHub Actions

The workflow runs on pushes to `main`. It checks and tests Python and the
frontend, builds and pushes a new Linux container tagged with the commit SHA,
and deploys the image by digest with OpenTofu. It uses the existing GCS backend
with the `sudoku` prefix and creates Artifact Registry if the stack is empty.

## Take down the current deployment

Run these commands from the initialized local checkout. Keep its deployment
inputs and export the Cloudflare DNS token in this shell so OpenTofu can remove
the managed CNAME. Review both plans before confirming. This removes the Cloud
Run service, domain mapping, DNS record, and Artifact Registry repository with
its images. The GCP project, state bucket, and any GitHub federation created
below are managed separately.

```sh
tofu -chdir=infra apply \
  -target=google_cloud_run_v2_service.app -var='deletion_protection=false'
tofu -chdir=infra destroy -var='deletion_protection=false'
```

The first command records that deletion is allowed. For a later teardown, if
CI deployed a newer digest than the one in `infra/release.auto.tfvars`, update
the local file to use the live digest before running the targeted apply.

## Set up Google Cloud authentication

Create the GitHub repository first and use a billed GCP project and an
existing state bucket, as described in the [deployment guide](README.md).
The commands below create a deploy service account and a Workload Identity
Federation provider restricted to this GitHub repository's numeric ID and its
`main` branch. Run them once as a project administrator. [Google Cloud federation guide](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)

```sh
PROJECT_ID='sudoku-checker-516119'
STATE_BUCKET="${PROJECT_ID}-tofu-state"
GITHUB_REPO='YOUR-GITHUB-OWNER/YOUR-REPO'
REPO_ID="$(gh api "repos/$GITHUB_REPO" --jq '.id')"
DEPLOY_ACCOUNT="sudoku-github-deploy@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud services enable iam.googleapis.com iamcredentials.googleapis.com \
  sts.googleapis.com cloudresourcemanager.googleapis.com --project="$PROJECT_ID"
gcloud iam service-accounts create sudoku-github-deploy --project="$PROJECT_ID"
gcloud iam workload-identity-pools create sudoku-github --project="$PROJECT_ID" \
  --location=global --display-name='Sudoku GitHub Actions'
POOL="$(gcloud iam workload-identity-pools describe sudoku-github \
  --project="$PROJECT_ID" --location=global --format='value(name)')"

gcloud iam workload-identity-pools providers create-oidc github-main \
  --project="$PROJECT_ID" --location=global --workload-identity-pool=sudoku-github \
  --issuer-uri='https://token.actions.githubusercontent.com' \
  --attribute-mapping='google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref' \
  --attribute-condition="assertion.repository_id == '${REPO_ID}' && assertion.ref == 'refs/heads/main'"

gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_ACCOUNT" \
  --project="$PROJECT_ID" --role='roles/iam.workloadIdentityUser' \
  --member="principalSet://iam.googleapis.com/${POOL}/attribute.repository_id/${REPO_ID}"

for role in roles/serviceusage.serviceUsageAdmin roles/artifactregistry.admin \
  roles/run.admin roles/iam.serviceAccountAdmin roles/iam.serviceAccountUser; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$DEPLOY_ACCOUNT" --role="$role"
done
gcloud storage buckets add-iam-policy-binding "gs://$STATE_BUCKET" \
  --member="serviceAccount:$DEPLOY_ACCOUNT" --role='roles/storage.objectAdmin'

printf 'GCP_WORKLOAD_IDENTITY_PROVIDER=%s/providers/github-main\n' "$POOL"
printf 'GCP_DEPLOY_SERVICE_ACCOUNT=%s\n' "$DEPLOY_ACCOUNT"
```

In Google Search Console, add the deploy service account as a verified owner
of your DNS zone so it can create the Cloud Run domain mapping after teardown.
[Cloud Run domain ownership](https://docs.cloud.google.com/run/docs/mapping-custom-domains#add_verified_domain_owners_to_other_users_or_service_accounts)

## Configure the GitHub repository

Under **Settings → Secrets and variables → Actions**, add these repository
variables. Use the existing state bucket name without the `gs://` prefix.

| Variable | Value |
| --- | --- |
| `GCP_PROJECT_ID` | `sudoku-checker-516119` |
| `GCP_REGION` | `us-central1` (the default if omitted) |
| `TOFU_STATE_BUCKET` | The existing state bucket |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | The provider resource name printed above |
| `GCP_DEPLOY_SERVICE_ACCOUNT` | The deploy service account email printed above |
| `CUSTOM_DOMAIN` | The full hostname from `infra/domain.auto.tfvars`, such as `sudoku.example.com` |
| `CLOUDFLARE_ZONE_ID` | The Zone ID from `infra/domain.auto.tfvars` |

Add the Cloudflare DNS-edit token as a repository **secret** named
`CLOUDFLARE_API_TOKEN`. Keep the credential and local `.auto.tfvars` files out
of the repository. Include `sudoku.jpg` and `sudoku_checker/digit_model.npz`
because the tests and container need them.

Once the repository settings are in place, a push to `main` triggers the
first run. The workflow checks the generated `run.app` URL after deploying.
The custom domain can take longer while Google provisions its certificate.
