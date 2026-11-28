// Holdings heatmap: a tile per coin, sized by value and coloured by unrealised profit.
// A tile flashes green or red when its price ticks up or down between polls.

import { useEffect, useRef, useState } from "react";

import type { Holding } from "../api";
import { compactMoney, pct, price } from "../format";

const FLASH_MS = 600;

export default function Heatmap({ holdings }: { holdings: Holding[] }) {
  if (holdings.length === 0) return <div className="heatmap" data-empty="true" />;
  const total = holdings.reduce((s, h) => s + h.value, 0);
  return (
    <div className="heatmap">
      {[...holdings]
        .sort((a, b) => b.value - a.value)
        .map((h) => (
          <Tile key={h.symbol} holding={h} share={total > 0 ? h.value / total : 1 / holdings.length} />
        ))}
    </div>
  );
}

function Tile({ holding, share }: { holding: Holding; share: number }) {
  const previous = useRef(holding.price);
  const [flash, setFlash] = useState<"" | "flash-up" | "flash-down">("");

  useEffect(() => {
    if (holding.price === previous.current) return;
    setFlash(holding.price > previous.current ? "flash-up" : "flash-down");
    previous.current = holding.price;
    const id = setTimeout(() => setFlash(""), FLASH_MS);
    return () => clearTimeout(id);
  }, [holding.price]);

  const cost = holding.quantity * holding.avg_cost;
  const returnPct = cost > 0 ? (holding.unrealized_pnl / cost) * 100 : 0;
  return (
    <div
      className={`heatmap-tile ${flash}`}
      data-pnl={holding.unrealized_pnl >= 0 ? "up" : "down"}
      style={{ flexGrow: Math.max(0.05, share) }}
      title={`${holding.quantity.toPrecision(6)} ${holding.symbol} @ ${price(holding.price)}, avg cost ${price(holding.avg_cost)}`}
    >
      <span className="heatmap-ticker">{holding.symbol}</span>
      <span className="heatmap-value">
        {compactMoney(holding.value)} · {pct(returnPct)}
      </span>
    </div>
  );
}
