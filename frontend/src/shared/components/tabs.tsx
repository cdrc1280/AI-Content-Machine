import { Link } from "react-router";

type Props = Readonly<{ label: string; tabs: readonly { to: string; label: string; current: boolean }[] }>;

/** A row of links that scrolls sideways on phones. */
export const Tabs = ({ label, tabs }: Props) => (
  <nav aria-label={label} className="-mx-4 mb-6 flex gap-1.5 overflow-x-auto px-4 pb-2 md:mx-0 md:flex-wrap md:px-0 md:pb-0">
    {tabs.map((tab) => (
      <Link
        key={tab.label}
        to={tab.to}
        aria-current={tab.current ? "true" : undefined}
        className="text-soft hover:bg-hover hover:text-ink aria-[current]:bg-ink aria-[current]:text-canvas rounded-control flex h-9 shrink-0 items-center px-3 text-sm font-semibold -outline-offset-2"
      >
        {tab.label}
      </Link>
    ))}
  </nav>
);
