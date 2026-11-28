#!/usr/bin/env bash
# Let GitHub Actions deploy to GCP without a stored key, via Workload Identity Federation.
# Run once after setup.sh:
#
#   GITHUB_REPO=your-user/crypto-desk ./deploy/github_wif.sh
#
# It prints the values to add in GitHub under Settings > Secrets and variables > Actions.
set -euo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh

: "${GITHUB_REPO:?Set GITHUB_REPO=owner/repo}"
POOL="github"
PROVIDER="github"
DEPLOYER="crypto-desk-deployer"
DEPLOYER_SA="${DEPLOYER}@${PROJECT_ID}.iam.gserviceaccount.com"
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"

gcloud iam service-accounts describe "$DEPLOYER_SA" >/dev/null 2>&1 \
  || gcloud iam service-accounts create "$DEPLOYER" --display-name "Crypto Desk GitHub deployer"

# What deploy.sh needs: build, push, deploy Cloud Run, schedule, check secrets, act as the runtime SAs.
# roles/viewer lets gcloud stream Cloud Build logs.
for role in roles/run.admin roles/cloudbuild.builds.editor roles/artifactregistry.writer \
            roles/cloudscheduler.admin roles/secretmanager.viewer roles/iam.serviceAccountUser \
            roles/storage.admin roles/serviceusage.serviceUsageConsumer roles/viewer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$DEPLOYER_SA" \
    --role "$role" --condition=None --quiet >/dev/null
done

gcloud iam workload-identity-pools describe "$POOL" --location global >/dev/null 2>&1 \
  || gcloud iam workload-identity-pools create "$POOL" --location global --display-name "GitHub Actions"

gcloud iam workload-identity-pools providers describe "$PROVIDER" --location global \
  --workload-identity-pool "$POOL" >/dev/null 2>&1 \
  || gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --location global \
       --workload-identity-pool "$POOL" --display-name "GitHub" \
       --issuer-uri "https://token.actions.githubusercontent.com" \
       --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository" \
       --attribute-condition "assertion.repository == '${GITHUB_REPO}'"

# Only workflows in this repository may impersonate the deployer.
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER_SA" --quiet >/dev/null \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}/attribute.repository/${GITHUB_REPO}"

cat <<EOF

Add these in GitHub (Settings > Secrets and variables > Actions):
  Variables:
    GCP_PROJECT_ID = ${PROJECT_ID}
    GCP_REGION     = ${REGION}
  Secrets:
    GCP_WORKLOAD_IDENTITY_PROVIDER = projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}/providers/${PROVIDER}
    GCP_SERVICE_ACCOUNT            = ${DEPLOYER_SA}
EOF
