import type { Transaction } from "../api";
import { dateOf, money, price } from "../format";

const MAX_ROWS = 15;

export default function Trades({ transactions }: { transactions: Transaction[] }) {
  return (
    <div className="txns">
      {transactions.length === 0 && <div className="txn-empty">No trades yet</div>}
      {transactions
        .slice(-MAX_ROWS)
        .reverse()
        .map((t, i) => {
          const side = t.quantity >= 0 ? "buy" : "sell";
          return (
            <div className="txn-row" key={`${t.timestamp}-${t.symbol}-${i}`} title={t.rationale}>
              <span className="txn-date">{dateOf(t.timestamp)}</span>
              <span className="txn-side" data-side={side}>
                {side.toUpperCase()}
              </span>
              <span className="txn-detail">
                {money(t.usd_value)} {t.symbol} @ {price(t.price)}
              </span>
            </div>
          );
        })}
    </div>
  );
}
