import { useEffect, useState } from "react";

// The theme is a data-theme attribute on <html>; the CSS reacts to it. Saved in localStorage.
const KEY = "crypto-desk-theme";
export type Theme = "dark" | "light";

function saved(): Theme {
  try {
    return (localStorage.getItem(KEY) as Theme | null) ?? "dark";
  } catch {
    return "dark";
  }
}

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(saved);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    window.dispatchEvent(new Event("themechange"));
    try {
      localStorage.setItem(KEY, theme);
    } catch {
      /* storage unavailable: the theme just won't persist */
    }
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))];
}
