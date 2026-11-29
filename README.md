# Crypto Desk

Four autonomous AI crypto traders that research, trade and rebalance around the clock.
Each is an [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/) agent with its own
strategy and MCP tools. A React dashboard follows them live.

Market data is free and needs **no API key**: [CoinGecko](https://www.coingecko.com/en/api) for prices
and the [Alternative.me Fear & Greed index](https://alternative.me/crypto/fear-and-greed-index/) for sentiment.
All trading is with paper money: each trader starts with $10,000.

| Trader | Style |
|---|---|
| **Holly** | HODL: mostly BTC/ETH, buys dips, rarely sells |
| **Momo** | Momentum: rides the 24h/7d leaders, 8% stop-loss |
| **Cass** | Contrarian: trades off the Fear & Greed index |
| **Dex** | Narrative rotation: AI, DeFi, L2s, memecoins |

Traders review their own results and may rewrite their strategies over time.

## Screenshots

**At launch:** every trader starts with $10,000 in cash, no holdings and no trades.

![Crypto Desk dashboard at launch](docs/images/dashboard-start.png)

**After 24 hours:** each trader has built positions, traded and rewritten its strategy. Dex leads during an Extreme Fear market.

![Crypto Desk dashboard after 24 hours](docs/images/dashboard-24h.png)

## How it works

```
                 ┌──────────────── Trader agent (one per trader) ────────────────┐
 desk.py ──────► │ MCP: accounts_server · market_server · push_server            │
 (each round)    │ tool: Researcher agent ── MCP: fetch · memory graph · Tavily  │
                 └───────────────────────────────┬───────────────────────────────┘
                                                 │ trades, logs
                                                 ▼
 React dashboard ◄── FastAPI   (api.py) ◄── storage: SQLite (local) / Firestore (GCP)
```

Rounds alternate between **trading** (finding new opportunities) and **rebalancing** (reviewing holdings).
Each trade pays a 0.1% fee, and the minimum order is $10. Market responses are cached in storage,
so every process shares CoinGecko's free rate limit.

| Path | What |
|---|---|
| `crypto_desk/desk.py` | Scheduler: runs a round, or loops |
| `crypto_desk/traders.py` | Trader and researcher agents |
| `crypto_desk/*_server.py` | MCP servers: accounts, market data, push |
| `crypto_desk/market.py` | CoinGecko and Fear & Greed client with caching |
| `crypto_desk/accounts.py` | Paper-trading accounts |
| `crypto_desk/storage.py` | SQLite or Firestore backend |
| `crypto_desk/api.py` | FastAPI app; also serves the built frontend |
| `frontend/` | React + Vite + TypeScript dashboard (uPlot charts) |
| `deploy/` | GCP setup and deploy scripts |

## Run locally

Prerequisites: Python 3.12+ with [uv](https://docs.astral.sh/uv/), and Node.js 20+.

```bash
cp .env.example .env              # add OPENAI_API_KEY (the rest is optional)
uv sync
cd frontend && npm install && cd ..
```

Then in three terminals:

```bash
uv run -m crypto_desk.api                        # API on http://127.0.0.1:8000
cd frontend && npm run dev                       # dashboard on http://localhost:5173
uv run -m crypto_desk.desk                       # the traders, a round every hour
```

Other commands:

```bash
uv run -m crypto_desk.desk --once --trader Holly # one round for one trader
uv run -m crypto_desk.reset                      # everyone back to $10,000
```

To serve the production build from FastAPI alone, run `npm run build` in `frontend/`
and open http://127.0.0.1:8000.

## Deploy to Google Cloud

The project runs on GCP as:

- **Cloud Run service** `crypto-desk-web`: uvicorn + FastAPI, serving the API and the React build.
  It scales to zero when nobody is watching.
- **Cloud Run job** `crypto-desk-trader`: one trading round per execution, from the same image.
- **Cloud Scheduler** `crypto-desk-hourly`: starts the job every hour.
- **Firestore**: accounts, logs (deleted automatically after 7 days) and the market cache.
- **Secret Manager**: API keys. **Artifact Registry**: the image, built by **Cloud Build**.

You need the [gcloud CLI](https://cloud.google.com/sdk/docs/install) and a project with billing enabled.
Docker is not needed locally. On Windows, run the scripts from Git Bash.

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
bash deploy/setup.sh      # once: APIs, Firestore, service accounts, secrets from .env
bash deploy/deploy.sh     # every release: build, deploy service + job, schedule
```

`deploy.sh` prints the dashboard URL. Useful follow-ups:

```bash
gcloud run jobs execute crypto-desk-trader --region asia-south1                      # a round now
gcloud run jobs execute crypto-desk-trader --region asia-south1 --args=-m,crypto_desk.reset --wait
```

Settings such as `REGION` (default `asia-south1`) and `SCHEDULE` (default hourly) are in
`deploy/config.sh`, and you can override them with environment variables. To change a secret,
edit `.env` and re-run `setup.sh`. Each job execution then picks up the latest version.

**Cost:** CoinGecko, Firestore and Cloud Run sit mostly in their free tiers at this scale.
The main cost is LLM usage: four agents every hour. Lower it by changing `SCHEDULE`
(e.g. `0 */4 * * *`) or `CRYPTO_MODEL`.

**Notes:**
- The dashboard is public and read-only. Remove `--allow-unauthenticated` in `deploy.sh` to make it private.
- On Cloud Run, the researcher's memory graph lasts only for a single round, because job containers are ephemeral.
  Trading history and strategies persist in Firestore.

## Continuous deployment from GitHub

`.github/workflows/deploy.yml` checks every push and pull request, and deploys every push to `main`.
It authenticates with Workload Identity Federation, so no service account key is stored in GitHub:

```bash
GITHUB_REPO=your-user/crypto-desk bash deploy/github_wif.sh
```

Then add the variables and secrets it prints under **Settings > Secrets and variables > Actions**.

## Configuration

All settings are optional except `OPENAI_API_KEY`. See `.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | | LLM for the agents |
| `TAVILY_API_KEY` | | Web search for the researcher; without it, the researcher fetches news sites directly |
| `PUSHOVER_USER`, `PUSHOVER_TOKEN` | | Push notifications after each round |
| `COINGECKO_DEMO_API_KEY` | | Higher CoinGecko rate limits |
| `CRYPTO_MODEL` | `gpt-5.4-mini` | Model for all traders |
| `CRYPTO_MODEL_HOLLY` etc. | | Per-trader model; `provider/model` names go through OpenRouter (`OPENROUTER_API_KEY`) |
| `CRYPTO_RUN_EVERY_N_MINUTES` | `60` | Local loop interval |
| `STORAGE` | `sqlite` | `firestore` on GCP (the Docker image sets it) |
