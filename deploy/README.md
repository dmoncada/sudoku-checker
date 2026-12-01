# Deploy to a new GCP project

Run these commands from the repository root in a terminal with `gcloud`,
OpenTofu, Docker with Buildx, and `jq`. Use an account that can create a
project, link billing, and manage resources in that project.

For automatic deployment on pushes to `main`, see the
[GitHub Actions setup and teardown commands](github-actions.md).

### Create the project and state bucket

Replace the project ID and billing account below. Both the project ID and
state bucket name must be globally unique. If your organization requires
new projects under a folder, add `--folder=FOLDER_ID` to the create command.
You can skip project creation and billing linkage if you already made a
billed project for this app.

```sh
PROJECT_ID='your-new-sudoku-project-id'
REGION='us-central1'
STATE_BUCKET="${PROJECT_ID}-tofu-state"

gcloud auth login
gcloud billing accounts list
BILLING_ACCOUNT='XXXXXX-XXXXXX-XXXXXX'

gcloud projects create "$PROJECT_ID" --name="Sudoku Checker"
gcloud billing projects link "$PROJECT_ID" --billing-account="$BILLING_ACCOUNT"
gcloud services enable serviceusage.googleapis.com cloudresourcemanager.googleapis.com \
  storage.googleapis.com --project="$PROJECT_ID"

gcloud auth application-default login
gcloud auth application-default set-quota-project "$PROJECT_ID"

gcloud storage buckets create "gs://$STATE_BUCKET" --project="$PROJECT_ID" \
  --location="$REGION" --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update "gs://$STATE_BUCKET" --versioning
```

The state bucket is created before OpenTofu initializes its GCS backend.
It holds deployment state. The app processes uploaded photos without a
storage bucket. [OpenTofu GCS backend](https://opentofu.org/docs/language/settings/backends/gcs/)

### Provision Artifact Registry

Run the setup script once per project. It initializes the OpenTofu backend
and applies just the Artifact Registry resources so there is somewhere to
push the first image. Review the plan at the confirmation prompt.

```sh
./deploy/setup.sh "$PROJECT_ID" "$STATE_BUCKET" "$REGION"
```

The Cloud Run service defaults to public browser access. To require
authenticated invocations, add `public_access = false` to
`infra/deploy.auto.tfvars` before running the release script.
[Cloud Run access control](https://docs.cloud.google.com/run/docs/securing/managing-access)

### Build, push, and deploy a release

Start Docker and run the release script. It builds a `linux/amd64` image
for Cloud Run, pushes it to Artifact Registry, and prompts you to approve
an OpenTofu plan using the pushed image's digest. Run the same script
for subsequent releases. [Cloud Run container requirements](https://docs.cloud.google.com/run/docs/container-contract)

```sh
./deploy/release.sh
```

Open the printed URL and upload `sudoku.jpg` to verify the deployment.
For a public service, you can also check the health endpoint:

```sh
SERVICE_URL="$(tofu -chdir=infra output -raw service_url)"
curl -fsS "${SERVICE_URL}/api/health"
```

Keep `infra/deploy.auto.tfvars` and `infra/release.auto.tfvars` for subsequent
plans. Use a separate checkout if you deploy to a second GCP project.

### Enable a custom domain

The OpenTofu configuration can create a Cloud Run domain mapping and publish
the CNAME returned by Google in Cloudflare. This uses Cloud Run's preview
domain-mapping feature, which is available in `us-central1`. Cloudflare serves
DNS for the record and Google serves HTTPS. By default, the service uses its
generated Cloud Run URL. The examples below use `sudoku.example.com` as the
custom hostname and `example.com` as the DNS zone. [Cloud Run domain mapping](https://docs.cloud.google.com/run/docs/mapping-custom-domains)

1. Run `gcloud domains list-user-verified`. If your zone is missing, run
   `gcloud domains verify example.com` with your zone name and follow Search
   Console's instructions to publish the Google verification TXT record at
   the root of the zone. Verify ownership with the Google account used by
   OpenTofu's Application Default Credentials.
2. Copy your Zone ID from the Cloudflare dashboard and create an
   **Edit zone DNS** token restricted to that zone. OpenTofu reads the token
   from the environment. [Cloudflare API tokens](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/)
3. After deploying the image at least once, set both values in the ignored
   `infra/domain.auto.tfvars` file. If the file already exists, add or update
   the hostname alongside your existing Zone ID. OpenTofu loads this file
   automatically.

   ```hcl
   custom_domain      = "sudoku.example.com"
   cloudflare_zone_id = "replace-with-your-cloudflare-zone-id"
   ```

4. From the repository root, run these commands and enter the token when prompted.

   ```sh
   printf 'Cloudflare API token: '
   read -rs CLOUDFLARE_API_TOKEN
   printf '\n'
   export CLOUDFLARE_API_TOKEN

   tofu -chdir=infra init
   tofu -chdir=infra apply
   ```

Google's certificate usually takes about 15 minutes and can take up to 24
hours. Keep the CNAME **DNS only** so Cloudflare's proxy stays out of certificate
validation. Provide the token for subsequent OpenTofu runs that manage the DNS
record. [Cloudflare proxy status](https://developers.cloudflare.com/dns/proxy-status/)

```sh
CUSTOM_DOMAIN_URL="$(tofu -chdir=infra output -raw custom_domain_url)"
dig +short CNAME "${CUSTOM_DOMAIN_URL#https://}"
curl -fsS "${CUSTOM_DOMAIN_URL}/api/health"
```
