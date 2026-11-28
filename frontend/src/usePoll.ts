import { useEffect, useRef, useState } from "react";

/** Call fetcher now and every intervalMs; keeps the last good value if a poll fails. */
export function usePoll<T>(fetcher: () => Promise<T>, intervalMs: number): T | null {
  const [value, setValue] = useState<T | null>(null);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  useEffect(() => {
    let cancelled = false;
    const tick = () =>
      fetcherRef
        .current()
        .then((v) => !cancelled && setValue(v))
        .catch((err) => console.error("poll failed", err));
    tick();
    const id = setInterval(tick, intervalMs);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [intervalMs]);

  return value;
}
