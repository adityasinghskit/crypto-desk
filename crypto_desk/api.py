"""Flask API for the Crypto Desk dashboard. It is read-only: the desk writes trades separately.

It also serves the built React app from frontend/dist, so in production a single
Cloud Run service hosts both. In development, Vite serves the app and proxies /api here.

    uv run -m crypto_desk.api                                   # development, port 8000
    gunicorn -b :8080 crypto_desk.api:app                       # production (Docker)
"""

import os

from flask import Flask, abort, jsonify, request, send_from_directory

from . import market
from .accounts import INITIAL_BALANCE, Account
from .roster import TRADERS
from .storage import PROJECT_ROOT, STORAGE, read_log

DIST = PROJECT_ROOT / "frontend" / "dist"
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

roster_by_name = {t["name"].lower(): t for t in TRADERS}
market.use_fast_fail()

app = Flask(__name__, static_folder=None)


def require_trader(name: str) -> dict:
    trader = roster_by_name.get(name.lower())
    if not trader:
        abort(404, description=f"Unknown trader {name}")
    return trader


@app.get("/api/health")
def health():
    return {"status": "ok", "storage": STORAGE}


@app.get("/api/traders")
def traders():
    return jsonify(TRADERS)


@app.get("/api/traders/<name>")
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


@app.get("/api/traders/<name>/logs")
def trader_logs(name: str):
    """Recent activity log lines, oldest first, with their display colour."""
    require_trader(name)
    last_n = min(request.args.get("last_n", 15, type=int), 100)
    return jsonify([
        {"datetime": ts, "type": kind, "message": message, "color": LOG_COLORS.get(kind, DEFAULT_LOG_COLOR)}
        for ts, kind, message in read_log(name, last_n)
    ])


@app.get("/api/market")
def market_overview():
    """Headline coin prices and the Fear & Greed index."""
    return {
        "source": "CoinGecko",
        "ticker": market.market_snapshot(TICKER),
        "fear_greed": market.fear_and_greed(7),
    }


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(error=str(error.description)), 404
    return error


@app.errorhandler(Exception)
def api_error(error):
    if hasattr(error, "code"):  # an HTTP error such as 404: let Flask render it
        return error
    app.logger.exception("API error")
    return jsonify(error=str(error)), 503


@app.get("/", defaults={"path": ""})
@app.get("/<path:path>")
def frontend(path: str):
    """The React app: real files from frontend/dist, anything else falls back to index.html."""
    if path.startswith("api/"):
        abort(404, description="Unknown API route")
    if not (DIST / "index.html").exists():
        return "Frontend not built. Run `npm run build` in frontend/, or use the Vite dev server.", 404
    if path and (DIST / path).is_file():
        return send_from_directory(DIST, path)
    return send_from_directory(DIST, "index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=True)
