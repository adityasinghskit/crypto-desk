// One trader's panel: value and profit, strategy, value chart, holdings heatmap,
// activity log and recent trades. Polls its own detail and log endpoints.

import { useEffect, useRef, useState } from "react";

import { getTraderLogs, type TraderDetail, type TraderInfo } from "../api";
import { money, parseStamp, pct, signedMoney, trend } from "../format";
import { usePoll } from "../usePoll";
import ActivityLog from "./ActivityLog";
import Heatmap from "./Heatmap";
import PortfolioChart, { type ChartPoint } from "./PortfolioChart";
import Trades from "./Trades";

const LOG_POLL_MS = 2000;
const CHART_MAX_POINTS = 5000;

interface Props {
  info: TraderInfo;
  fetchDetail: (name: string) => Promise<TraderDetail>;
  pollMs: number;
  onDetail: (detail: TraderDetail) => void;
  isLeader: boolean;
}

export default function TraderPanel({ info, fetchDetail, pollMs, onDetail, isLeader }: Props) {
  const detail = usePoll(() => fetchDetail(info.name), pollMs);
  const logs = usePoll(() => getTraderLogs(info.name), LOG_POLL_MS);
  const [chart, setChart] = useState<ChartPoint[]>([]);
  const seeded = useRef(false);

  // Seed the chart from the stored history once, then add a live point on every poll
  // so the line keeps moving with prices between trading rounds.
  useEffect(() => {
    if (!detail) return;
    onDetail(detail);
    setChart((prev) => {
      const base = seeded.current
        ? prev
        : detail.time_series.map((p) => ({ t: parseStamp(p.datetime).getTime() / 1000, value: p.value }));
      seeded.current = true;
      return [...base, { t: Date.now() / 1000, value: detail.portfolio_value }].slice(-CHART_MAX_POINTS);
    });
  }, [detail, onDetail]);

  const strategy = detail?.strategy.trim() ?? "";

  return (
    <section className="panel" data-leader={isLeader ? "true" : undefined}>
      <header className="panel-head">
        <span className="panel-name">{info.name}</span>
        <span className="panel-sub">
          {info.model_name} · {info.lastname}
        </span>
        <span className="panel-value" data-trend={detail ? trend(detail.pnl) : "flat"}>
          {detail ? money(detail.portfolio_value) : "–"}
        </span>
        {detail && (
          <span className="panel-pnl" data-trend={trend(detail.pnl)}>
            {signedMoney(detail.pnl)} ({pct(detail.pnl_pct, 2)}) · cash {money(detail.balance)}
          </span>
        )}
        <span className={`panel-strategy${strategy ? "" : " empty"}`} title={strategy}>
          {strategy || "No strategy set yet"}
        </span>
      </header>
      <PortfolioChart points={chart} />
      <Heatmap holdings={detail?.holdings ?? []} />
      <div className="panel-bottom">
        <div className="panel-col">
          <span className="panel-col-label">Activity</span>
          <ActivityLog rows={logs ?? []} />
        </div>
        <div className="panel-col">
          <span className="panel-col-label">Recent trades</span>
          <Trades transactions={detail?.transactions ?? []} />
        </div>
      </div>
    </section>
  );
}
