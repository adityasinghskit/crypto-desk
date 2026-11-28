# Shared settings for the deploy scripts. Override any of them with environment variables,
# e.g.  PROJECT_ID=my-project REGION=us-central1 ./deploy/deploy.sh

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${REGION:-asia-south1}"           # Cloud Run, Firestore, Scheduler and Artifact Registry
REPO="${REPO:-crypto-desk}"               # Artifact Registry repository
SERVICE="${SERVICE:-crypto-desk-web}"     # Cloud Run service: FastAPI + React dashboard
JOB="${JOB:-crypto-desk-trader}"          # Cloud Run job: one trading round per execution
SCHEDULE="${SCHEDULE:-0 */3 * * *}"         # cron (UTC) for trading rounds: hourly
SCHEDULER_JOB="${SCHEDULER_JOB:-crypto-desk-hourly}"

RUNTIME_SA="crypto-desk-runtime@${PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULER_SA="crypto-desk-scheduler@${PROJECT_ID}.iam.gserviceaccount.com"

# Secret Manager secrets the job reads. Only those that exist are attached.
JOB_SECRETS=(OPENAI_API_KEY TAVILY_API_KEY PUSHOVER_USER PUSHOVER_TOKEN COINGECKO_DEMO_API_KEY OPENROUTER_API_KEY)
SERVICE_SECRETS=(COINGECKO_DEMO_API_KEY)

if [[ -z "$PROJECT_ID" ]]; then
  echo "Set PROJECT_ID or run: gcloud config set project YOUR_PROJECT" >&2
  exit 1
fi
