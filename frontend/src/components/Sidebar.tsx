import type { MarketOverview, TraderDetail } from "../api";
import { pct, price, trend } from "../format";
import { useTheme } from "../theme";

interface Props {
  market: MarketOverview | null;
  details: TraderDetail[];
}

export default function Sidebar({ market, details }: Props) {
  const [, toggleTheme] = useTheme();
  const fearGreed = market?.fear_greed[0];
  const returns = [...details].sort((a, b) => b.pnl_pct - a.pnl_pct);

  return (
    <aside className="sidebar">
      <div className="brand-block">
        <h1 className="brand">Crypto Desk</h1>
        <p className="brand-sub">Autonomous MCP traders · 24/7</p>
      </div>

      <section className="market">
        <span className="section-label">Market data</span>
        <div className="market-badge" data-live={market ? "true" : "false"}>
          <span className="market-dot" />
          <span>{market ? market.source : "Connecting"}</span>
        </div>
        <ul className="ticker">
          {market?.ticker.map((c) => (
            <li key={c.symbol} className="ticker-row">
              <span className="ticker-symbol">{c.symbol}</span>
              <span className="ticker-price">{price(c.price)}</span>
              <span className="ticker-change" data-trend={trend(c.change_24h_pct)}>
                {pct(c.change_24h_pct)}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {fearGreed && (
        <section className="fear-greed">
          <span className="section-label">Fear &amp; Greed</span>
          <div className="fg-value">
            <span className="fg-number">{fearGreed.value}</span>
            <span className="fg-class">{fearGreed.classification}</span>
          </div>
          <div className="fg-bar">
            <span className="fg-marker" style={{ left: `${fearGreed.value}%` }} />
          </div>
          <div className="fg-history" title="Last 7 days, oldest first">
            {[...(market?.fear_greed ?? [])].reverse().map((d) => (
              <span key={d.date} className="fg-day" style={{ height: `${Math.max(8, d.value)}%` }} title={`${d.date}: ${d.value}`} />
            ))}
          </div>
        </section>
      )}

      <section className="returns">
        <span className="section-label">Returns</span>
        <ul className="returns-list">
          {returns.map((d) => (
            <li key={d.name} className="returns-row">
              <span className="returns-name">{d.name}</span>
              <span className="returns-pct" data-trend={trend(d.pnl_pct)}>
                {pct(d.pnl_pct)}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <div className="sidebar-spacer" />
      <button className="theme-toggle" onClick={toggleTheme} aria-label="Toggle theme">
        <svg className="theme-icon icon-moon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        </svg>
        <svg className="theme-icon icon-sun" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
        </svg>
      </button>
    </aside>
  );
}
