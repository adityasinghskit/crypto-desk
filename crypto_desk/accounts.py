"""Paper-trading crypto accounts. Coins are bought by dollar amount and held in fractions."""

import json

from pydantic import BaseModel

from .market import get_price, get_prices
from .storage import read_account, utc_now, write_account, write_log

INITIAL_BALANCE = 10_000.0
FEE = 0.001  # 0.1% per trade, like a typical exchange taker fee
MIN_ORDER_USD = 10.0
MAX_SERIES_POINTS = 2000  # keeps each account well inside Firestore's 1 MB document limit


def now() -> str:
    return utc_now()


class Transaction(BaseModel):
    symbol: str
    quantity: float  # negative for a sale
    price: float
    usd_value: float
    fee: float
    timestamp: str
    rationale: str


class Account(BaseModel):
    name: str
    balance: float
    strategy: str
    holdings: dict[str, float]
    transactions: list[Transaction]
    portfolio_value_time_series: list[tuple[str, float]]

    @classmethod
    def get(cls, name: str) -> "Account":
        fields = read_account(name)
        if not fields:
            fields = {
                "name": name.lower(),
                "balance": INITIAL_BALANCE,
                "strategy": "",
                "holdings": {},
                "transactions": [],
                "portfolio_value_time_series": [],
            }
            write_account(name, fields)
        return cls(**fields)

    def save(self) -> None:
        write_account(self.name, self.model_dump())

    def reset(self, strategy: str = "") -> None:
        self.balance = INITIAL_BALANCE
        self.strategy = strategy
        self.holdings = {}
        self.transactions = []
        self.portfolio_value_time_series = []
        self.save()

    def buy(self, symbol: str, usd_amount: float, rationale: str) -> str:
        """Spend usd_amount (fee included) on a coin."""
        symbol = symbol.strip().upper()
        if usd_amount < MIN_ORDER_USD:
            raise ValueError(f"Minimum order is ${MIN_ORDER_USD:.0f}.")
        if usd_amount > self.balance + 1e-6:
            raise ValueError(f"Insufficient cash: you have ${self.balance:,.2f}.")
        price = get_price(symbol)
        fee = usd_amount * FEE
        quantity = (usd_amount - fee) / price
        self.holdings[symbol] = self.holdings.get(symbol, 0.0) + quantity
        self.balance -= usd_amount
        self.transactions.append(Transaction(
            symbol=symbol, quantity=quantity, price=price, usd_value=usd_amount,
            fee=fee, timestamp=now(), rationale=rationale,
        ))
        self.save()
        write_log(self.name, "account", f"Bought ${usd_amount:,.2f} of {symbol} @ ${price:,.4f}")
        return "Completed. Latest details:\n" + self.report()

    def sell(self, symbol: str, fraction: float, rationale: str) -> str:
        """Sell a fraction (0 to 1) of the current holding in a coin."""
        symbol = symbol.strip().upper()
        held = self.holdings.get(symbol, 0.0)
        if held <= 0:
            raise ValueError(f"You do not hold any {symbol}.")
        if not 0 < fraction <= 1:
            raise ValueError("fraction must be greater than 0 and at most 1 (1 sells everything).")
        price = get_price(symbol)
        quantity = held * fraction
        proceeds = quantity * price
        fee = proceeds * FEE
        remaining = held - quantity
        if fraction == 1 or remaining * price < 0.01:
            del self.holdings[symbol]
        else:
            self.holdings[symbol] = remaining
        self.balance += proceeds - fee
        self.transactions.append(Transaction(
            symbol=symbol, quantity=-quantity, price=price, usd_value=proceeds,
            fee=fee, timestamp=now(), rationale=rationale,
        ))
        self.save()
        write_log(self.name, "account", f"Sold {fraction:.0%} of {symbol} @ ${price:,.4f}")
        return "Completed. Latest details:\n" + self.report()

    def holdings_detail(self) -> list[dict]:
        """Each holding with its price, value and unrealised profit against average cost."""
        if not self.holdings:
            return []
        prices = get_prices(list(self.holdings))
        detail = []
        for symbol, quantity in self.holdings.items():
            buys = [t for t in self.transactions if t.symbol == symbol and t.quantity > 0]
            bought = sum(t.quantity for t in buys)
            avg_cost = sum(t.usd_value for t in buys) / bought if bought else 0.0
            value = quantity * prices[symbol]
            detail.append({
                "symbol": symbol,
                "quantity": quantity,
                "price": prices[symbol],
                "avg_cost": avg_cost,
                "value": value,
                "unrealized_pnl": value - quantity * avg_cost,
            })
        return detail

    def portfolio_value(self) -> float:
        return self.balance + sum(h["value"] for h in self.holdings_detail())

    def record_value(self, value: float) -> None:
        """Add a point to the portfolio value chart."""
        self.portfolio_value_time_series.append((now(), value))
        del self.portfolio_value_time_series[:-MAX_SERIES_POINTS]
        self.save()

    def report(self) -> str:
        """The account as JSON, and a new point on the portfolio value chart."""
        holdings = self.holdings_detail()
        value = self.balance + sum(h["value"] for h in holdings)
        self.record_value(value)
        data = {
            "name": self.name,
            "cash_balance": self.balance,
            "holdings": holdings,
            "total_portfolio_value": value,
            "total_profit_loss": value - INITIAL_BALANCE,
            "recent_transactions": [t.model_dump() for t in self.transactions[-10:]],
        }
        write_log(self.name, "account", "Retrieved account details")
        return json.dumps(data)

    def change_strategy(self, strategy: str) -> str:
        self.strategy = strategy
        self.save()
        write_log(self.name, "account", "Changed strategy")
        return "Changed strategy"
