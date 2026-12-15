import { type CSSProperties, useCallback, useState } from "react";
import { Outlet, ScrollRestoration } from "react-router";
import { useSystem } from "@/features/settings/api";
import { useMedia } from "@/shared/lib/media";
import { PhoneTabBar, PhoneTopBar } from "./phone-bars";
import { Sidebar } from "./sidebar";

const SAVED = "sidebar";

/** Sidebar on wide screens, a rail of icons on tablets, a top bar and tab bar on phones. */
export function Layout() {
  const system = useSystem();
  const phone = useMedia("(max-width: 767px)");
  const roomy = useMedia("(min-width: 1024px)");
  const [closed, setClosed] = useState(() => localStorage.getItem(SAVED) === "closed");
  const rail = closed || !roomy;

  const toggle = useCallback(() => {
    localStorage.setItem(SAVED, closed ? "open" : "closed");
    setClosed(!closed);
  }, [closed]);

  return (
    <div
      style={{ "--sidebar": rail ? "3.75rem" : "15rem" } as CSSProperties}
      className="min-h-dvh max-md:pb-[calc(4rem+env(safe-area-inset-bottom))] md:grid md:grid-cols-[var(--sidebar)_minmax(0,1fr)] md:transition-[grid-template-columns] md:duration-200"
    >
      <a
        href="#main"
        className="bg-accent text-on-accent rounded-control sr-only z-30 px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      {phone ? <PhoneTopBar /> : <Sidebar rail={rail} onToggle={roomy ? toggle : undefined} />}
      <main id="main" tabIndex={-1} className="min-w-0 outline-none">
        {system.data && !system.data.worker_running && (
          <p role="alert" className="bg-caution/10 border-caution/30 border-b px-4 py-2.5 md:px-8">
            <strong className="text-caution">The worker is not running.</strong> Videos wait until you start it with{" "}
            <code>docker compose up -d</code>.
          </p>
        )}
        <Outlet />
      </main>
      {phone && <PhoneTabBar />}
      <ScrollRestoration />
    </div>
  );
}
