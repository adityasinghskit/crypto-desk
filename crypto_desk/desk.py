"""The Crypto Desk scheduler. Crypto never closes, so the traders run around the clock.

    uv run -m crypto_desk.desk                  # loop: a round every CRYPTO_RUN_EVERY_N_MINUTES
    uv run -m crypto_desk.desk --once           # one round, then exit (what the Cloud Run job runs)
    uv run -m crypto_desk.desk --once --trader Holly

Rounds alternate between finding new trades and rebalancing. The round number is
stored, so the alternation carries on across separate --once runs.
"""

import argparse
import asyncio
import os

from agents import add_trace_processor
from dotenv import load_dotenv

from .accounts import Account
from .reset import reset_traders
from .roster import NAMES, TRADERS
from .storage import cache_get, cache_put
from .tracers import LogTracer
from .traders import CryptoTrader

load_dotenv(override=True)

RUN_EVERY_N_MINUTES = int(os.getenv("CRYPTO_RUN_EVERY_N_MINUTES", "60"))
ROUND_KEY = "desk:round"


def create_traders(only: str | None = None) -> list[CryptoTrader]:
    traders = [CryptoTrader(t["name"], t["lastname"], t["model_name"]) for t in TRADERS]
    return [t for t in traders if not only or t.name.lower() == only.lower()]


async def run_round(traders: list[CryptoTrader]) -> None:
    round_number = cache_get(ROUND_KEY, None) or 0
    do_trade = round_number % 2 == 0
    print(f"Round {round_number}: {'trading' if do_trade else 'rebalancing'}")
    for trader in traders:
        trader.do_trade = do_trade
    await asyncio.gather(*[t.run() for t in traders])
    for trader in traders:
        account = Account.get(trader.name)
        account.record_value(account.portfolio_value())  # a fresh point for the dashboard chart
    cache_put(ROUND_KEY, round_number + 1)


async def run(once: bool, only: str | None) -> None:
    add_trace_processor(LogTracer())
    if not Account.get(NAMES[0]).strategy:
        reset_traders()  # first run: set up the accounts and strategies
    traders = create_traders(only)
    if not traders:
        raise SystemExit(f"No trader named {only}; choose from {', '.join(NAMES)}")
    while True:
        await run_round(traders)
        if once:
            return
        print(f"Next round in {RUN_EVERY_N_MINUTES} minutes")
        await asyncio.sleep(RUN_EVERY_N_MINUTES * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Crypto Desk traders")
    parser.add_argument("--once", action="store_true", help="run a single round and exit")
    parser.add_argument("--trader", help="run only this trader")
    args = parser.parse_args()
    asyncio.run(run(args.once, args.trader))
