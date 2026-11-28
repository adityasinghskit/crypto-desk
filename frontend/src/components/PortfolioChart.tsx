// Portfolio value line chart: a thin uPlot wrapper. The line and its soft fill are
// green or red by whether the trader is up since the start of the series.

import { useEffect, useRef } from "react";
import uPlot, { type Options } from "uplot";
import "uplot/dist/uPlot.min.css";

export interface ChartPoint {
  t: number; // unix seconds
  value: number;
}

const MIN_HEIGHT = 110;

export default function PortfolioChart({ points }: { points: ChartPoint[] }) {
  const host = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot | null>(null);

  useEffect(() => {
    const el = host.current!;
    const opts: Options = {
      width: 1,
      height: 1,
      pxAlign: false,
      cursor: { show: false },
      legend: { show: false },
      scales: {
        // A single point would otherwise span years; show a short window until more arrive.
        x: { time: true, range: (_u, min, max) => (min === max ? [min - 300, max + 30] : [min, max]) },
        y: {
          range: (_u, min, max) =>
            min === max ? [min - 100, max + 100] : [min - (max - min) * 0.1, max + (max - min) * 0.1],
        },
      },
      axes: [
        { stroke: () => cssVar("--fg-muted"), grid: { stroke: () => cssVar("--grid") } },
        {
          stroke: () => cssVar("--fg-muted"),
          grid: { stroke: () => cssVar("--grid") },
          size: 72,
          values: (_u, splits) => splits.map((n) => `$${Math.round(n).toLocaleString("en-US")}`),
        },
      ],
      series: [{}, { stroke: (u) => trendColor(u), fill: (u) => fillGradient(u), width: 2 }],
    };
    const chart = new uPlot(opts, [[], []], el);
    plot.current = chart;

    const syncSize = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        chart.setSize({ width: Math.floor(rect.width), height: Math.max(MIN_HEIGHT, Math.floor(rect.height)) });
      }
    };
    const observer = new ResizeObserver(syncSize);
    observer.observe(el);
    const redraw = () => chart.redraw();
    window.addEventListener("themechange", redraw);
    return () => {
      observer.disconnect();
      window.removeEventListener("themechange", redraw);
      chart.destroy();
      plot.current = null;
    };
  }, []);

  useEffect(() => {
    plot.current?.setData([points.map((p) => p.t), points.map((p) => p.value)]);
  }, [points]);

  return (
    <div className="panel-chart" ref={host}>
      {points.length === 0 && <div className="chart-empty">Loading portfolio…</div>}
    </div>
  );
}

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function trendColor(u: uPlot): string {
  const ys = u.data[1] as number[];
  const up = ys.length > 1 ? ys[ys.length - 1] >= ys[0] : true;
  return cssVar(up ? "--trend-up" : "--trend-down") || (up ? "#3fbf7f" : "#e05560");
}

function fillGradient(u: uPlot): CanvasGradient {
  const color = trendColor(u);
  const { ctx, bbox } = u;
  const grad = ctx.createLinearGradient(0, bbox.top, 0, bbox.top + bbox.height);
  grad.addColorStop(0, hexToRgba(color, 0.28));
  grad.addColorStop(1, hexToRgba(color, 0));
  return grad;
}

function hexToRgba(hex: string, alpha: number): string {
  const h = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}
