from mcp.server.fastmcp import FastMCP

from .accounts import Account

mcp = FastMCP("crypto_accounts_server")


@mcp.tool()
async def get_account(name: str) -> str:
    """Get the account: cash, holdings with value and unrealised P&L, total value, recent trades.

    Args:
        name: The name of the account holder
    """
    return Account.get(name).report()


@mcp.tool()
async def buy_crypto(name: str, symbol: str, usd_amount: float, rationale: str) -> str:
    """Buy a coin by spending a dollar amount (a 0.1% fee is taken from it). Minimum $10.

    Args:
        name: The name of the account holder
        symbol: The coin ticker, e.g. BTC, ETH, SOL
        usd_amount: How many US dollars of cash to spend
        rationale: Why this purchase fits the account's strategy
    """
    return Account.get(name).buy(symbol, usd_amount, rationale)


@mcp.tool()
async def sell_crypto(name: str, symbol: str, fraction: float, rationale: str) -> str:
    """Sell part or all of a holding (a 0.1% fee is taken from the proceeds).

    Args:
        name: The name of the account holder
        symbol: The coin ticker, e.g. BTC, ETH, SOL
        fraction: Share of the current holding to sell, from 0 to 1; 1 sells it all, 0.5 sells half
        rationale: Why this sale fits the account's strategy
    """
    return Account.get(name).sell(symbol, fraction, rationale)


@mcp.tool()
async def change_strategy(name: str, strategy: str) -> str:
    """At your discretion, change your trading strategy for the future.

    Args:
        name: The name of the account holder
        strategy: The new strategy for the account
    """
    return Account.get(name).change_strategy(strategy)


if __name__ == "__main__":
    mcp.run(transport="stdio")
