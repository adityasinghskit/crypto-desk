#!/usr/bin/env bash
# Delete everything setup.sh and deploy.sh created: the scheduler, the trading job, the web
# service, container images, secrets, service accounts and (unless KEEP_FIRESTORE=1) Firestore.
# Missing resources are skipped, so it is safe to re-run.
#
#   bash deploy/teardown.sh                    # asks before deleting
#   KEEP_FIRESTORE=1 bash deploy/teardown.sh   # keep portfolios and trade history
#   YES=1 bash deploy/teardown.sh              # no prompt
set -uo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh

echo "This permanently deletes Crypto Desk from project $PROJECT_ID ($REGION):"
echo "  scheduler $SCHEDULER_JOB, job $JOB, service $SERVICE, image repo $REPO,"
echo "  secrets ${JOB_SECRETS[*]},"
echo "  service accounts crypto-desk-runtime and crypto-desk-scheduler"
[[ "${KEEP_FIRESTORE:-}" == 1 ]] || echo "  and the Firestore (default) database: all portfolios, trades and logs"
if [[ "${YES:-}" != 1 ]]; then
  read -r -p "Type the project id to confirm: " answer
  [[ "$answer" == "$PROJECT_ID" ]] || { echo "Cancelled."; exit 1; }
fi

run() {  # Run a delete; report but don't stop if the resource is already gone.
  echo "==> $1"; shift
  "$@" --quiet 2>&1 | sed 's/^/    /' || true
}

run "Scheduler $SCHEDULER_JOB" gcloud scheduler jobs delete "$SCHEDULER_JOB" --project "$PROJECT_ID" --location "$REGION"
run "Trading job $JOB"         gcloud run jobs delete "$JOB" --project "$PROJECT_ID" --region "$REGION"
run "Web service $SERVICE"     gcloud run services delete "$SERVICE" --project "$PROJECT_ID" --region "$REGION"
run "Image repository $REPO"   gcloud artifacts repositories delete "$REPO" --project "$PROJECT_ID" --location "$REGION"

for name in "${JOB_SECRETS[@]}"; do
  gcloud secrets describe "$name" --project "$PROJECT_ID" >/dev/null 2>&1 \
    && run "Secret $name" gcloud secrets delete "$name" --project "$PROJECT_ID"
done

# Remove the role bindings first so the policy isn't left with "deleted:serviceAccount" entries.
unbind() {
  gcloud projects remove-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$1" --role "$2" \
    --condition=None --quiet >/dev/null 2>&1 && echo "    removed $2 from $1" || true
}
echo "==> Role bindings"
unbind "$RUNTIME_SA" roles/datastore.user
unbind "$RUNTIME_SA" roles/secretmanager.secretAccessor
unbind "$SCHEDULER_SA" roles/run.invoker
run "Service account crypto-desk-runtime"   gcloud iam service-accounts delete "$RUNTIME_SA" --project "$PROJECT_ID"
run "Service account crypto-desk-scheduler" gcloud iam service-accounts delete "$SCHEDULER_SA" --project "$PROJECT_ID"

if [[ "${KEEP_FIRESTORE:-}" != 1 ]]; then
  run "Firestore (default) database" gcloud firestore databases delete --database="(default)" --project "$PROJECT_ID"
fi

# Cloud Build uploads the source of each build here; delete it only if nothing else uses Cloud Build.
BUCKET="gs://${PROJECT_ID}_cloudbuild"
echo
echo "Done. Left in place on purpose (shared with anything else in the project):"
echo "  - enabled APIs (free when unused)"
echo "  - Cloud Build's roles on the project's default compute service account"
echo "  - build source uploads in $BUCKET  ->  gcloud storage rm -r $BUCKET"
echo "If this project exists only for Crypto Desk, deleting it removes everything:"
echo "  gcloud projects delete $PROJECT_ID"
