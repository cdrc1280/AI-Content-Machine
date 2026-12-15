import type { ReactNode } from "react";
import { Link } from "react-router";

/** Where a tile sits. The places are in `.bento` in index.css. */
export type Place = "need" | "make" | "pick" | "plan" | "view" | "goal" | "show" | "cost" | "base";

type Props = Readonly<{ place: Place; title: string; more?: { to: string; label: string }; children: ReactNode }>;

export const Tile = ({ place, title, more, children }: Props) => (
  <section style={{ gridArea: place }} className="surface flex flex-col p-4 md:p-5">
    <header className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="text-sm font-bold">{title}</h2>
      {more && <More {...more} />}
    </header>
    {children}
  </section>
);

export const More = ({ to, label }: Readonly<{ to: string; label: string }>) => (
  <Link to={to} className="text-accent shrink-0 text-sm font-semibold underline-offset-4 hover:underline">
    {label}
  </Link>
);

/** The one number a tile is about. */
export const Figure = ({ children, unit }: Readonly<{ children: ReactNode; unit: string }>) => (
  <p className="flex flex-wrap items-baseline gap-x-2">
    <strong className="text-3xl leading-none font-bold tracking-tight">{children}</strong>
    <span className="text-soft text-sm">{unit}</span>
  </p>
);
