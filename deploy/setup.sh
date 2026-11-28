#!/usr/bin/env bash
# One-time GCP setup: APIs, Artifact Registry, Firestore, service accounts and secrets.
# Safe to re-run; it skips what already exists and adds new secret versions from .env.
#
#   gcloud auth login
#   gcloud config set project YOUR_PROJECT
#   ./deploy/setup.sh                 # reads secrets from the nearest .env (or ENV_FILE=path/to/.env)
set -euo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh

echo "==> Project $PROJECT_ID, region $REGION"
gcloud config set project "$PROJECT_ID" >/dev/null

echo "==> Enabling APIs"
gcloud services enable \
  run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  firestore.googleapis.com secretmanager.googleapis.com cloudscheduler.googleapis.com iam.googleapis.com

echo "==> Artifact Registry repository $REPO"
gcloud artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1 \
  || gcloud artifacts repositories create "$REPO" --repository-format=docker --location "$REGION"

echo "==> Firestore (native mode)"
gcloud firestore databases describe --database="(default)" >/dev/null 2>&1 \
  || gcloud firestore databases create --location="$REGION" --type=firestore-native
# Delete activity logs automatically once their expire_at passes (7 days).
gcloud firestore fields ttls update expire_at --collection-group=entries --enable-ttl --async --quiet || true

echo "==> Service accounts"
create_sa() {
  gcloud iam service-accounts describe "$1@${PROJECT_ID}.iam.gserviceaccount.com" >/dev/null 2>&1 \
    || gcloud iam service-accounts create "$1" --display-name "$2"
}
grant() {
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$1" --role "$2" \
    --condition=None --quiet >/dev/null
}
create_sa crypto-desk-runtime "Crypto Desk runtime (web service and trading job)"
create_sa crypto-desk-scheduler "Crypto Desk scheduler (starts trading rounds)"
grant "$RUNTIME_SA" roles/datastore.user
grant "$RUNTIME_SA" roles/secretmanager.secretAccessor
grant "$SCHEDULER_SA" roles/run.invoker

# Cloud Build runs as the Compute Engine default service account in newer projects;
# make sure it can push images and write build logs.
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
BUILD_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
grant "$BUILD_SA" roles/artifactregistry.writer
grant "$BUILD_SA" roles/logging.logWriter
grant "$BUILD_SA" roles/storage.objectViewer

echo "==> Secrets"
find_env_file() {
  # Like python-dotenv: the nearest .env in this folder or any parent.
  local dir="$PWD"
  while [[ "$dir" != "/" && -n "$dir" ]]; do
    [[ -f "$dir/.env" ]] && { echo "$dir/.env"; return; }
    dir="$(dirname "$dir")"
  done
}
ENV_FILE="${ENV_FILE:-$(find_env_file)}"
echo "    reading values from ${ENV_FILE:-environment variables only}"
env_value() {
  # The value for KEY from the environment, else from $ENV_FILE (KEY=VALUE lines, quotes stripped).
  local key="$1" value="${!1:-}"
  if [[ -z "$value" && -f "$ENV_FILE" ]]; then
    value="$(grep -E "^${key}=" "$ENV_FILE" | tail -1 | cut -d= -f2- | tr -d '\r' | sed -E 's/^["'\'']|["'\'']$//g')"
  fi
  printf '%s' "$value"
}
for name in "${JOB_SECRETS[@]}"; do
  value="$(env_value "$name")"
  if [[ -z "$value" ]]; then
    echo "    $name: not set, skipping"
    continue
  fi
  gcloud secrets describe "$name" >/dev/null 2>&1 \
    || gcloud secrets create "$name" --replication-policy=automatic >/dev/null
  printf '%s' "$value" | gcloud secrets versions add "$name" --data-file=- >/dev/null
  echo "    $name: stored"
done

echo "==> Setup complete. Next: ./deploy/deploy.sh"
