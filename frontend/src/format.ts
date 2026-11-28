export function money(n: number, digits = 0): string {
  return n.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function signedMoney(n: number): string {
  return `${n >= 0 ? "+" : "-"}${money(Math.abs(n))}`;
}

export function compactMoney(n: number): string {
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(1)}k`;
  return `$${n.toFixed(0)}`;
}

export function price(n: number): string {
  // Coins range from $100k (BTC) to fractions of a cent (memecoins).
  if (n >= 1000) return money(n, 0);
  if (n >= 1) return money(n, 2);
  return `$${n.toPrecision(3)}`;
}

export function pct(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined) return "–";
  return `${n >= 0 ? "+" : ""}${n.toFixed(digits)}%`;
}

export function trend(n: number | null | undefined): "up" | "down" {
  return (n ?? 0) >= 0 ? "up" : "down";
}

/** Parse a stored timestamp. New ones are UTC ISO ("...Z"); older ones are "YYYY-MM-DD HH:MM:SS". */
export function parseStamp(stamp: string): Date {
  return new Date(stamp.includes("T") ? stamp : stamp.replace(" ", "T"));
}

export function timeOf(stamp: string): string {
  return parseStamp(stamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function dateOf(stamp: string): string {
  return parseStamp(stamp).toLocaleDateString([], { month: "2-digit", day: "2-digit" });
}
