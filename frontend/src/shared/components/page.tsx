import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

type PageProps = Readonly<{
  title: string;
  intro?: ReactNode;
  back?: { to: string; label: string };
  action?: ReactNode;
  children: ReactNode;
}>;

export function Page({ title, intro, back, action, children }: PageProps) {
  return (
    <div className="w-full px-4 py-6 md:px-8 md:py-8">
      <title>{`${title} · Offcam Studio`}</title>
      <header className="mb-6 md:mb-7">
        {back && (
          <Link to={back.to} className="text-soft hover:text-ink mb-3 inline-flex items-center gap-1.5 text-sm font-medium">
            <ArrowLeft aria-hidden className="size-4" />
            {back.label}
          </Link>
        )}
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
          <div className="min-w-0">
            <h1 className="max-w-5xl text-2xl leading-tight font-bold break-words md:text-[1.75rem]">{title}</h1>
            {intro && <p className="text-soft mt-1.5 max-w-4xl">{intro}</p>}
          </div>
          {action}
        </div>
      </header>
      {children}
    </div>
  );
}

type SectionProps = Readonly<{
  title: ReactNode;
  intro?: string;
  aside?: ReactNode;
  /** Puts the title beside the content on wide screens. */
  split?: boolean;
  children: ReactNode;
}>;

export function Section({ title, intro, aside, split, children }: SectionProps) {
  return (
    <section className={`surface p-5 md:p-6 ${split ? "gap-x-10 xl:grid xl:grid-cols-[15rem_minmax(0,1fr)]" : ""}`}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base leading-snug font-bold">{title}</h2>
          {intro && <p className="text-soft mt-1 max-w-prose text-sm">{intro}</p>}
        </div>
        {aside}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}
