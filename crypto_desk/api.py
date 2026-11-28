"""FastAPI app for the Crypto Desk dashboard. It is read-only: the desk writes trades separately.

It also serves the built React app from frontend/dist, so in production a single
Cloud Run service hosts both. In development, Vite serves the app and proxies /api here.

    uv run -m crypto_desk.api                                   # development, port 8000
    uvicorn crypto_desk.api:app --host 0.0.0.0 --port 8080      # production (Docker)

Endpoints are plain `def` functions on purpose: storage and market calls block, so
FastAPI runs them in its thread pool instead of on the event loop.
"""

import logging
import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import market
from .accounts import INITIAL_BALANCE, Account
from .roster import TRADERS
from .storage import PROJECT_ROOT, STORAGE, read_log

DIST = (PROJECT_ROOT / "frontend" / "dist").resolve()
TICKER = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE"]

# Same colours as the trading floor's activity log.
LOG_COLORS = {
    "trace": "#87CEEB",
    "agent": "#00dddd",
    "function": "#00dd00",
    "generation": "#dddd00",
    "response": "#aa00dd",
    "account": "#dd0000",
}
DEFAULT_LOG_COLOR = "#87CEEB"

logger = logging.getLogger(__name__)
roster_by_name = {t["name"].lower(): t for t in TRADERS}
market.use_fast_fail()

app = FastAPI(title="Crypto Desk", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")


def require_trader(name: str) -> dict:
    trader = roster_by_name.get(name.lower())
    if not trader:
        raise HTTPException(404, detail=f"Unknown trader {name}")
    return trader


@app.get("/api/health")
def health():
    return {"status": "ok", "storage": STORAGE}


@app.get("/api/traders")
def traders():
    return TRADERS


@app.get("/api/traders/{name}")
def trader(name: str):
    """A trader's full state: value, profit, holdings, trades and value history."""
    info = require_trader(name)
    account = Account.get(name)
    holdings = account.holdings_detail()
    value = account.balance + sum(h["value"] for h in holdings)
    return {
        **info,
        "balance": account.balance,
        "strategy": account.strategy,
        "portfolio_value": value,
        "pnl": value - INITIAL_BALANCE,
        "pnl_pct": (value / INITIAL_BALANCE - 1) * 100,
        "holdings": holdings,
        "transactions": [t.model_dump() for t in account.transactions[-50:]],
        "time_series": [{"datetime": ts, "value": v} for ts, v in account.portfolio_value_time_series],
    }


@app.get("/api/traders/{name}/logs")
def trader_logs(name: str, last_n: int = Query(15, ge=1)):
    """Recent activity log lines, oldest first, with their display colour."""
    require_trader(name)
    return [
        {"datetime": ts, "type": kind, "message": message, "color": LOG_COLORS.get(kind, DEFAULT_LOG_COLOR)}
        for ts, kind, message in read_log(name, min(last_n, 100))
    ]


@app.get("/api/market")
def market_overview():
    """Headline coin prices and the Fear & Greed index."""
    return {
        "source": "CoinGecko",
        "ticker": market.market_snapshot(TICKER),
        "fear_greed": market.fear_and_greed(7),
    }


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, error: StarletteHTTPException):
    """HTTP errors as {"error": ...}, the shape the dashboard expects."""
    return JSONResponse({"error": str(error.detail)}, status_code=error.status_code, headers=error.headers)


@app.exception_handler(Exception)
async def api_error(request: Request, error: Exception):
    logger.exception("API error on %s", request.url.path)
    return JSONResponse({"error": str(error)}, status_code=503)


# Registered last so the API routes above take precedence.
@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def frontend(path: str):
    """The React app: real files from frontend/dist, anything else falls back to index.html."""
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, detail="Unknown API route")
    if not (DIST / "index.html").exists():
        return PlainTextResponse(
            "Frontend not built. Run `npm run build` in frontend/, or use the Vite dev server.", status_code=404
        )
    if path:
        file = (DIST / path).resolve()
        if file.is_relative_to(DIST) and file.is_file():  # no escaping dist/ with ../
            return FileResponse(file)
    return FileResponse(DIST / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("crypto_desk.api:app", host="127.0.0.1", port=int(os.getenv("PORT", "8000")), reload=True)
