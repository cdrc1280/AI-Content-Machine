import type { ReactNode } from "react";

/** A link to another website. */
export const Out = ({ href, children }: Readonly<{ href: string; children: ReactNode }>) => (
  <a href={href} target="_blank" rel="noreferrer" className="text-accent font-semibold underline underline-offset-2">
    {children}
  </a>
);
