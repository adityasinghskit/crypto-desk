// Polls the API and lays out the sidebar plus one panel per trader.
// The desk trades on its own schedule; the dashboard only reads.

import { useCallback, useState } from "react";

import { getMarket, getTrader, getTraders, type TraderDetail } from "./api";
import Sidebar from "./components/Sidebar";
import TraderPanel from "./components/TraderPanel";
import { usePoll } from "./usePoll";

const DATA_POLL_MS = 10_000;
const MARKET_POLL_MS = 60_000;

export default function App() {
  const traders = usePoll(getTraders, 5 * 60_000);
  const market = usePoll(getMarket, MARKET_POLL_MS);
  const [details, setDetails] = useState<Record<string, TraderDetail>>({});

  const onDetail = useCallback((detail: TraderDetail) => {
    setDetails((prev) => ({ ...prev, [detail.name]: detail }));
  }, []);

  const values = Object.values(details).map((d) => d.portfolio_value);
  const best = Math.max(...values);
  // Only crown a single clear leader; a tie (e.g. before any trading) highlights nobody.
  const leader = values.filter((v) => v === best).length === 1
    ? Object.values(details).find((d) => d.portfolio_value === best)?.name
    : undefined;

  return (
    <>
      <Sidebar market={market} details={Object.values(details)} />
      <main className="panels">
        {traders?.map((t) => (
          <TraderPanel
            key={t.name}
            info={t}
            fetchDetail={getTrader}
            pollMs={DATA_POLL_MS}
            onDetail={onDetail}
            isLeader={leader === t.name}
          />
        ))}
      </main>
    </>
  );
}
