import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark" | "system";

const listeners = new Set<() => void>();
const root = document.documentElement;

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

const current = (): Theme => (root.dataset.theme as Theme | undefined) ?? "system";

export const useTheme = () => useSyncExternalStore(subscribe, current);

/** `public/theme.js` applies the saved value before the first paint. */
export function setTheme(theme: Theme) {
  if (theme === "system") {
    delete root.dataset.theme;
    localStorage.removeItem("theme");
  } else {
    root.dataset.theme = theme;
    localStorage.setItem("theme", theme);
  }
  listeners.forEach((listener) => listener());
}
