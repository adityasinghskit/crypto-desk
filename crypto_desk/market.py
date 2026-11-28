"""Crypto market data from CoinGecko's free public API, plus the Fear & Greed index.

No key is needed. The free tier allows a few dozen calls a minute, so every response
is cached in SQLite (shared by all processes) and rate-limit errors are retried with
backoff. If CoinGecko is unreachable, the last cached value is used instead.

Optionally set COINGECKO_DEMO_API_KEY (free from coingecko.com) for higher limits.
"""

import json
import os
import time

import requests
from dotenv import load_dotenv

from .storage import cache_get, cache_put

load_dotenv(override=True)

BASE_URL = "https://api.coingecko.com/api/v3"
FEAR_GREED_URL = "https://api.alternative.me/fng/"
API_KEY = os.getenv("COINGECKO_DEMO_API_KEY")
PRICE_TTL = 60  # seconds a price stays fresh
DATA_TTL = 300  # seconds market lists, trending and history stay fresh
RETRIES = 4

# Common tickers map to CoinGecko ids directly; anything else is looked up via search.
KNOWN_IDS = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin",
    "XRP": "ripple", "ADA": "cardano", "DOGE": "dogecoin", "AVAX": "avalanche-2",
    "DOT": "polkadot", "LINK": "chainlink", "LTC": "litecoin", "TRX": "tron",
    "TON": "the-open-network", "SHIB": "shiba-inu", "UNI": "uniswap", "ATOM": "cosmos",
    "NEAR": "near", "APT": "aptos", "ARB": "arbitrum", "OP": "optimism", "SUI": "sui",
    "PEPE": "pepe", "AAVE": "aave", "XLM": "stellar", "BCH": "bitcoin-cash",
    "HBAR": "hedera-hashgraph", "USDT": "tether", "USDC": "usd-coin",
}


retries = RETRIES
request_timeout = 20


def use_fast_fail() -> None:
    """For the dashboard API: don't sit through rate-limit backoff, and accept slightly older prices.

    The agents can afford to wait for a fresh price before trading; a web request can't,
    so it fails fast and falls back to the last cached value instead.
    """
    global retries, request_timeout, PRICE_TTL
    retries, request_timeout, PRICE_TTL = 1, 8, 120


def _fetch(url: str, params: dict) -> object:
    headers = {"x-cg-demo-api-key": API_KEY} if API_KEY and url.startswith(BASE_URL) else {}
    delay = 2.0
    for attempt in range(retries):
        response = requests.get(url, params=params, headers=headers, timeout=request_timeout)
        if response.status_code == 429 and attempt < retries - 1:
            time.sleep(delay)
            delay *= 2
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError("unreachable")


def _get(url: str, params: dict | None = None, ttl: float = DATA_TTL) -> object:
    """GET with a shared cache; falls back to a stale cached response if the call fails."""
    params = params or {}
    key = url + "?" + json.dumps(params, sort_keys=True)
    cached = cache_get(key, ttl)
    if cached is not None:
        return cached
    try:
        data = _fetch(url, params)
    except Exception as e:
        stale = cache_get(key, None)
        if stale is not None:
            print(f"Market data unavailable ({e}); using cached data")
            return stale
        raise
    cache_put(key, data)
    return data


def coin_id(symbol: str) -> str:
    """The CoinGecko id for a ticker like BTC, picking the largest coin with that ticker."""
    symbol = symbol.strip().upper()
    if symbol in KNOWN_IDS:
        return KNOWN_IDS[symbol]
    results = _get(f"{BASE_URL}/search", {"query": symbol}, ttl=7 * 86400)
    for coin in results.get("coins", []):
        if coin["symbol"].upper() == symbol:
            return coin["id"]
    raise ValueError(f"Unknown crypto symbol {symbol}")


def get_prices(symbols: list[str]) -> dict[str, float]:
    """Current USD prices for several tickers in one API call, e.g. {'BTC': 61547.0}."""
    symbols = [s.strip().upper() for s in symbols]
    prices, missing = {}, {}
    for symbol in symbols:
        cached = cache_get(f"price:{symbol}", PRICE_TTL)
        if cached is not None:
            prices[symbol] = cached
        else:
            missing[coin_id(symbol)] = symbol
    if missing:
        try:
            data = _fetch(f"{BASE_URL}/simple/price", {"ids": ",".join(missing), "vs_currencies": "usd"})
        except Exception as e:
            print(f"Price API unavailable ({e}); using last known prices")
            data = {}
        for cg_id, symbol in missing.items():
            if cg_id in data and "usd" in data[cg_id]:
                prices[symbol] = float(data[cg_id]["usd"])
                cache_put(f"price:{symbol}", prices[symbol])
            else:
                last = cache_get(f"price:{symbol}", None)
                if last is None:
                    raise ValueError(f"No price available for {symbol}")
                prices[symbol] = last
    return prices


def get_price(symbol: str) -> float:
    return get_prices([symbol])[symbol.strip().upper()]


def _summarise_market(coin: dict) -> dict:
    return {
        "symbol": coin["symbol"].upper(),
        "name": coin["name"],
        "rank": coin.get("market_cap_rank"),
        "price": coin.get("current_price"),
        "change_1h_pct": coin.get("price_change_percentage_1h_in_currency"),
        "change_24h_pct": coin.get("price_change_percentage_24h_in_currency"),
        "change_7d_pct": coin.get("price_change_percentage_7d_in_currency"),
        "market_cap": coin.get("market_cap"),
        "volume_24h": coin.get("total_volume"),
        "high_24h": coin.get("high_24h"),
        "low_24h": coin.get("low_24h"),
        "pct_below_all_time_high": coin.get("ath_change_percentage"),
    }


def market_snapshot(symbols: list[str]) -> list[dict]:
    """Price, 1h/24h/7d change, market cap, volume and distance from all-time high."""
    ids = sorted({coin_id(s) for s in symbols})
    data = _get(
        f"{BASE_URL}/coins/markets",
        {"vs_currency": "usd", "ids": ",".join(ids), "price_change_percentage": "1h,24h,7d"},
        ttl=PRICE_TTL,
    )
    return [_summarise_market(coin) for coin in data]


def top_coins(limit: int = 25) -> list[dict]:
    """The largest coins by market cap with their recent performance."""
    limit = max(1, min(limit, 100))
    data = _get(
        f"{BASE_URL}/coins/markets",
        {"vs_currency": "usd", "order": "market_cap_desc", "per_page": limit, "page": 1,
         "price_change_percentage": "1h,24h,7d"},
    )
    return [_summarise_market(coin) for coin in data]


def trending_coins() -> list[dict]:
    """The coins most searched on CoinGecko in the last 24 hours."""
    data = _get(f"{BASE_URL}/search/trending")
    trending = []
    for entry in data.get("coins", []):
        item = entry["item"]
        details = item.get("data", {})
        trending.append({
            "symbol": item["symbol"].upper(),
            "name": item["name"],
            "rank": item.get("market_cap_rank"),
            "price": details.get("price"),
            "change_24h_pct": details.get("price_change_percentage_24h", {}).get("usd"),
        })
    return trending


def price_history(symbol: str, days: int = 7, points: int = 24) -> dict:
    """A down-sampled price history with the period's high, low and change."""
    days = max(1, min(days, 365))
    data = _get(f"{BASE_URL}/coins/{coin_id(symbol)}/market_chart", {"vs_currency": "usd", "days": days})
    series = data.get("prices", [])
    if not series:
        raise ValueError(f"No price history for {symbol}")
    step = max(1, len(series) // points)
    sampled = series[::step] + ([series[-1]] if (len(series) - 1) % step else [])
    closes = [p for _, p in series]
    return {
        "symbol": symbol.upper(),
        "days": days,
        "start_price": closes[0],
        "end_price": closes[-1],
        "change_pct": (closes[-1] / closes[0] - 1) * 100,
        "high": max(closes),
        "low": min(closes),
        "series": [
            {"time": time.strftime("%Y-%m-%d %H:%M", time.gmtime(ms / 1000)), "price": round(p, 6)}
            for ms, p in sampled
        ],
    }


def fear_and_greed(days: int = 7) -> list[dict]:
    """The Crypto Fear & Greed index (0 = extreme fear, 100 = extreme greed), newest first."""
    data = _get(FEAR_GREED_URL, {"limit": max(1, min(days, 30))}, ttl=3600)
    return [
        {
            "date": time.strftime("%Y-%m-%d", time.gmtime(int(d["timestamp"]))),
            "value": int(d["value"]),
            "classification": d["value_classification"],
        }
        for d in data.get("data", [])
    ]
