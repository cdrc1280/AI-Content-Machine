import type { ReactNode } from "react";

/** One grey block. Give it the size of what will replace it. */
export const Skeleton = ({ className = "" }: Readonly<{ className?: string }>) => (
  <span className={`skeleton rounded-control block ${className}`} />
);

/** Fades in after a moment, so a fast answer never flashes a skeleton. */
export const Loading = ({ children, height }: Readonly<{ children: ReactNode; height?: number }>) => (
  <div role="status" aria-label="Loading" className="loading" style={height !== undefined ? { height, overflow: "hidden" } : undefined}>
    {children}
  </div>
);

/**
 * The real content with stand-in data. Labels stay readable, while inputs, buttons and everything marked `data-value`
 * turn grey, so it has exactly the height of what replaces it.
 */
export const Ghost = ({ children }: Readonly<{ children: ReactNode }>) => (
  <div inert className="ghost">
    {children}
  </div>
);

/** A list of two-line rows. */
export const SkeletonRows = ({ rows }: Readonly<{ rows: number }>) => (
  <div className="grid gap-5">
    {Array.from({ length: rows }, (_, i) => (
      <div key={i} className="grid gap-2">
        <Skeleton className="h-4 w-3/4" />
        <Skeleton className="h-4 w-1/3" />
      </div>
    ))}
  </div>
);
