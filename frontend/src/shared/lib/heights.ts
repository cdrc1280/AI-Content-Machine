const SAVED = "heights";
const MOST = 80;

// Content wraps differently at each width, so a height only counts for the width it was measured at.
const at = (name: string) => `${name}@${window.innerWidth}`;

function read(): [string, number][] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(SAVED) ?? "[]");
    return Array.isArray(saved) ? (saved as [string, number][]) : [];
  } catch {
    return []; // an unreadable value only costs a less exact skeleton
  }
}

export const lastHeight = (name: string): number | undefined => read().find(([key]) => key === at(name))?.[1];

export function rememberHeight(name: string, height: number): void {
  const others = read().filter(([key]) => key !== at(name));
  localStorage.setItem(SAVED, JSON.stringify([[at(name), height], ...others].slice(0, MOST)));
}
