// Client for the Crypto Desk FastAPI backend. Paths are relative: Vite proxies /api in
// development, and FastAPI serves this app from the same origin in production.

export interface TraderInfo {
  name: string;
  lastname: string;
  model_name: string;
}

export interface Holding {
  symbol: string;
  quantity: number;
  price: number;
  avg_cost: number;
  value: number;
  unrealized_pnl: number;
}

export interface Transaction {
  symbol: string;
  quantity: number; // negative for a sale
  price: number;
  usd_value: number;
  fee: number;
  timestamp: string;
  rationale: string;
}

export interface TimePoint {
  datetime: string;
  value: number;
}

export interface TraderDetail extends TraderInfo {
  balance: number;
  strategy: string;
  portfolio_value: number;
  pnl: number;
  pnl_pct: number;
  holdings: Holding[];
  transactions: Transaction[];
  time_series: TimePoint[];
}

export interface LogRow {
  datetime: string;
  type: string;
  message: string;
  color: string;
}

export interface Coin {
  symbol: string;
  name: string;
  price: number;
  change_24h_pct: number | null;
}

export interface FearGreed {
  date: string;
  value: number;
  classification: string;
}

export interface MarketOverview {
  source: string;
  ticker: Coin[];
  fear_greed: FearGreed[];
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`);
  return r.json() as Promise<T>;
}

export const getTraders = () => get<TraderInfo[]>("/api/traders");
export const getTrader = (name: string) => get<TraderDetail>(`/api/traders/${encodeURIComponent(name)}`);
export const getTraderLogs = (name: string, lastN = 15) =>
  get<LogRow[]>(`/api/traders/${encodeURIComponent(name)}/logs?last_n=${lastN}`);
export const getMarket = () => get<MarketOverview>("/api/market");
