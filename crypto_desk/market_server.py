from mcp.server.fastmcp import FastMCP

from . import market

mcp = FastMCP("crypto_market_server")


@mcp.tool()
async def get_price(symbol: str) -> float:
    """The current US dollar price of a coin.

    Args:
        symbol: The coin ticker, e.g. BTC, ETH, SOL
    """
    return market.get_price(symbol)


@mcp.tool()
async def get_market_snapshot(symbols: list[str]) -> list[dict]:
    """Price, 1h/24h/7d % change, market cap, 24h volume and % below all-time high for coins.

    Args:
        symbols: Coin tickers, e.g. ["BTC", "ETH", "SOL"]
    """
    return market.market_snapshot(symbols)


@mcp.tool()
async def get_top_coins(limit: int = 25) -> list[dict]:
    """The largest coins by market cap with price, recent % changes and volume.

    Args:
        limit: How many coins to return, up to 100
    """
    return market.top_coins(limit)


@mcp.tool()
async def get_trending_coins() -> list[dict]:
    """The coins most searched on CoinGecko in the last 24 hours: a gauge of retail attention."""
    return market.trending_coins()


@mcp.tool()
async def get_price_history(symbol: str, days: int = 7) -> dict:
    """Price history for a coin: start, end, % change, high, low and a sampled series.

    Args:
        symbol: The coin ticker, e.g. BTC
        days: How many days back to look, from 1 to 365
    """
    return market.price_history(symbol, days)


@mcp.tool()
async def get_fear_and_greed_index(days: int = 7) -> list[dict]:
    """The Crypto Fear & Greed index, newest first: 0 is extreme fear, 100 is extreme greed.

    Args:
        days: How many days of readings to return, up to 30
    """
    return market.fear_and_greed(days)


if __name__ == "__main__":
    mcp.run(transport="stdio")
