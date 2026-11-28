#!/usr/bin/env bash
# Build the image with Cloud Build, then deploy the web service, the trading job and its schedule.
# Run ./deploy/setup.sh once first. Re-run this script for every release.
set -euo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh

TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/crypto-desk:${TAG}"
ENV_VARS="STORAGE=firestore,GOOGLE_CLOUD_PROJECT=${PROJECT_ID}"

secret_flags() {
  # --set-secrets for each named secret that exists in Secret Manager.
  local pairs=()
  for name in "$@"; do
    gcloud secrets describe "$name" --project "$PROJECT_ID" >/dev/null 2>&1 && pairs+=("${name}=${name}:latest")
  done
  if ((${#pairs[@]})); then
    local IFS=,
    echo "--set-secrets=${pairs[*]}"
  fi
}

echo "==> Building $IMAGE"
gcloud builds submit --project "$PROJECT_ID" --region "$REGION" --tag "$IMAGE" .

echo "==> Deploying web service $SERVICE"
# The dashboard is public and read-only. Remove --allow-unauthenticated to make it private.
gcloud run deploy "$SERVICE" \
  --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" \
  --service-account "$RUNTIME_SA" --allow-unauthenticated \
  --set-env-vars "$ENV_VARS" $(secret_flags "${SERVICE_SECRETS[@]}") \
  --cpu 1 --memory 512Mi --min-instances 0 --max-instances 3

echo "==> Deploying trading job $JOB"
gcloud run jobs deploy "$JOB" \
  --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" \
  --service-account "$RUNTIME_SA" \
  --command python --args="-m,crypto_desk.desk,--once" \
  --set-env-vars "$ENV_VARS" $(secret_flags "${JOB_SECRETS[@]}") \
  --cpu 2 --memory 2Gi --task-timeout 3600 --max-retries 0

echo "==> Scheduling $JOB: '$SCHEDULE' (UTC)"
RUN_URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB}:run"
SCHEDULER_ARGS=(
  --project "$PROJECT_ID" --location "$REGION" --schedule "$SCHEDULE" --time-zone UTC
  --uri "$RUN_URI" --http-method POST
  --oauth-service-account-email "$SCHEDULER_SA"
  --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
)
if gcloud scheduler jobs describe "$SCHEDULER_JOB" --project "$PROJECT_ID" --location "$REGION" >/dev/null 2>&1; then
  gcloud scheduler jobs update http "$SCHEDULER_JOB" "${SCHEDULER_ARGS[@]}"
else
  gcloud scheduler jobs create http "$SCHEDULER_JOB" "${SCHEDULER_ARGS[@]}"
fi

URL="$(gcloud run services describe "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --format='value(status.url)')"
echo
echo "Dashboard:      $URL"
echo "Run a round:    gcloud run jobs execute $JOB --region $REGION"
echo "Reset accounts: gcloud run jobs execute $JOB --region $REGION --args=-m,crypto_desk.reset --wait"
